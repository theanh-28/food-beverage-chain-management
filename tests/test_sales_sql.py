"""Kiểm SQL Sales: tổng tiền, giá chốt, trạng thái và thanh toán cạnh tranh."""

from contextlib import contextmanager
from pathlib import Path
import re
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
SALES = ROOT / "database/modules/sales"



@contextmanager
def _sales_isolated_connection(database_url):
    """Create a disposable schema with foundation migrations; never fall back to public."""
    import psycopg

    schema = f"sales_test_{uuid4().hex}"
    quoted_schema = f'"{schema}"'
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {quoted_schema}")
    try:
        options = f"-c search_path={schema}"
        with psycopg.connect(database_url, options=options) as conn:
            for migration_name in (
                "001_create_tables.sql",
                "002_base_constraints.sql",
                "003_review_schema_alignment.sql",
            ):
                migration = (ROOT / "database/migrations" / migration_name).read_text(encoding="utf-8")
                conn.execute(migration, prepare=False)
            yield conn
    finally:
        with psycopg.connect(database_url, autocommit=True) as admin:
            admin.execute(f"DROP SCHEMA IF EXISTS {quoted_schema} CASCADE")


EXPECTED_OPERATIONS = {
    "list_orders.sql": "SELECT",
    "order_detail.sql": "fn_calculate_order_totals",
    "create_draft.sql": "fn_sales_create_draft",
    "add_line.sql": "fn_sales_add_line",
    "update_line.sql": "fn_sales_update_line",
    "delete_line.sql": "fn_sales_delete_line",
    "update_order.sql": "fn_sales_update_order",
    "confirm_order.sql": "fn_sales_confirm_order",
    "pay_order.sql": "fn_sales_pay_order",
    "change_status.sql": "fn_sales_change_status",
}


def test_all_sales_operations_have_executable_sql():
    for filename, expected in EXPECTED_OPERATIONS.items():
        folder = "queries" if filename in {"list_orders.sql", "order_detail.sql"} else "procedures"
        statement = (SALES / folder / filename).read_text(encoding="utf-8").strip()
        executable = re.sub(r"/\*.*?\*/|--[^\r\n]*", "", statement, flags=re.DOTALL).strip()
        assert executable, f"{filename} is still a comments-only skeleton"
        assert expected.lower() in executable.lower(), filename


def test_sales_add_line_locks_product_rows_against_inventory_updates():
    objects = (SALES / "sales_objects.sql").read_text(encoding="utf-8")
    add_line = objects.split("CREATE OR REPLACE FUNCTION fn_sales_add_line", 1)[1].split(
        "CREATE OR REPLACE FUNCTION fn_sales_update_line", 1
    )[0]
    assert re.search(
        r"FROM san_pham\s+WHERE ma_sp=p_product_id AND trang_thai_sp='DANG_BAN'\s+FOR SHARE",
        add_line,
        flags=re.IGNORECASE,
    )
    assert re.search(r"FOR SHARE OF sp", add_line, flags=re.IGNORECASE)


def test_sales_list_orders_accepts_null_filters(database_url):
    statement = (SALES / "queries/list_orders.sql").read_text(encoding="utf-8")
    params = {
        "branch_id": None,
        "date_from": None,
        "date_to": None,
        "status": None,
    }
    with _sales_isolated_connection(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(statement, params)
            cur.fetchall()


def test_sales_objects_define_calculation_and_workflows():
    objects = (SALES / "sales_objects.sql").read_text(encoding="utf-8")
    required = [
        "fn_calculate_order_totals",
        "fn_sales_create_draft",
        "fn_sales_add_line",
        "fn_sales_update_line",
        "fn_sales_delete_line",
        "fn_sales_update_order",
        "fn_sales_confirm_order",
        "fn_sales_pay_order",
        "fn_sales_change_status",
    ]
    for function_name in required:
        assert re.search(rf"CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\s+{function_name}\b",
                         objects, flags=re.IGNORECASE), function_name
    assert "fn_check_employee_permission" in objects


def test_sales_does_not_change_foundation_migrations_or_registry():
    assert not list((ROOT / "database/migrations").glob("004_sales*.sql"))
    registry = (ROOT / "app/db/registry.py").read_text(encoding="utf-8")
    assert 'register_operation("sales.pay_order"' in registry


def test_sales_happy_path_and_order_totals(database_url):
    import psycopg

    objects = (SALES / "sales_objects.sql").read_text(encoding="utf-8")
    with _sales_isolated_connection(database_url) as conn:
        try:
            with conn.cursor() as cur:
                # HR owns the real implementation. This transaction-local stub lets CI
                # exercise Sales before the HR migration is merged.
                cur.execute(
                    """
                    CREATE OR REPLACE FUNCTION fn_check_employee_permission(
                        employee_id text, permission text, branch_id text, occurred_at timestamptz
                    ) RETURNS TABLE(allowed boolean, reason_code text)
                    LANGUAGE sql AS $fn$ SELECT true, NULL::text $fn$;
                    """
                )
                cur.execute(objects)

                # Deferred branch/employee FKs allow the circular manager relationship
                # to be seeded within this transaction.
                cur.execute(
                    """
                    INSERT INTO chi_nhanh
                    (ma_cn,ten_cn,dia_chi_cn,sdt_cn,ngay_khai_truong,trang_thai_cn,ma_nv_phu_trach)
                    VALUES ('CN_SALES_TEST','Sales test','Test address','0900000000',
                            CURRENT_DATE,'HOAT_DONG','NV_SALES_TEST');
                    INSERT INTO nhan_vien
                    (ma_nv,ho_ten,sdt_nv,email_nv,ngay_vao_lam,trang_thai_nv,chuc_vu,
                     luong_ca_nhan,ma_cn)
                    VALUES ('NV_SALES_TEST','Sales tester','0900000001','sales-test@example.test',
                            CURRENT_DATE,'DANG_LAM','THU_NGAN',0,'CN_SALES_TEST');
                    INSERT INTO san_pham
                    (ma_sp,ten_mon,kich_co,loai_sp,trang_thai_sp,gia_ban)
                    VALUES ('SP_SALES_TEST','Test drink','M','DO_UONG','DANG_BAN',100);
                    """
                )
                cur.execute(
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_TEST','NV_SALES_TEST','MANG_DI','{}'::jsonb
                    )
                    """
                )
                order_id, _, status, _ = cur.fetchone()
                assert status == "NHAP"

                # A drink line must have quantity exactly one.
                try:
                    with conn.transaction():
                        cur.execute(
                            "SELECT * FROM fn_sales_add_line(%s,'SP_SALES_TEST',2,NULL,NULL)",
                            (order_id,),
                        )
                except psycopg.errors.RaiseException:
                    pass
                else:
                    raise AssertionError("a drink line with quantity 2 was accepted")

                cur.execute(
                    """
                    SELECT * FROM fn_sales_add_line(
                        %s,'SP_SALES_TEST',1,NULL,NULL
                    )
                    """,
                    (order_id,),
                )
                assert cur.fetchone()[1] == 1

                cur.execute(
                    """
                    SELECT * FROM fn_sales_update_order(
                        %s,NULL,'PHAN_TRAM',10,NULL
                    )
                    """,
                    (order_id,),
                )
                updated = cur.fetchone()
                assert updated[-2] == 10
                assert updated[-1] == 90

                cur.execute(
                    "SELECT * FROM fn_sales_confirm_order(%s,'NV_SALES_TEST')",
                    (order_id,),
                )
                assert cur.fetchone()[1] == "DA_XAC_NHAN"

                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_change_status(%s,'DANG_CHE_BIEN','NV_SALES_EDGE')",
                    (order_id,),
                    "unpaid confirmed order entered preparation",
                )
                cur.execute(
                    "SELECT trang_thai_don, trang_thai_tt FROM don_hang WHERE ma_don=%s",
                    (order_id,),
                )
                assert cur.fetchone() == ("DA_XAC_NHAN", "CHUA_THANH_TOAN")

                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_change_status(%s,'DANG_CHE_BIEN','NV_SALES_EDGE')",
                    (order_id,),
                    "unpaid confirmed order entered preparation",
                )
                cur.execute(
                    "SELECT trang_thai_don, trang_thai_tt FROM don_hang WHERE ma_don=%s",
                    (order_id,),
                )
                assert cur.fetchone() == ("DA_XAC_NHAN", "CHUA_THANH_TOAN")

                cur.execute(
                    "SELECT * FROM fn_sales_pay_order(%s,'TIEN_MAT',NULL)",
                    (order_id,),
                )
                payment = cur.fetchone()
                assert payment[1] == "DA_THANH_TOAN"
                assert payment[3] == 90

                # The row lock/state check must prevent a second payment.
                try:
                    with conn.transaction():
                        cur.execute(
                            "SELECT * FROM fn_sales_pay_order(%s,'TIEN_MAT',NULL)",
                            (order_id,),
                        )
                except psycopg.errors.RaiseException:
                    pass
                else:
                    raise AssertionError("duplicate payment was accepted")

                cur.execute(
                    "SELECT * FROM fn_sales_change_status(%s,'DANG_CHE_BIEN','NV_SALES_TEST')",
                    (order_id,),
                )
                assert cur.fetchone()[1] == "DANG_CHE_BIEN"

                cur.execute(
                    "SELECT * FROM fn_sales_change_status(%s,'HOAN_TAT','NV_SALES_TEST')",
                    (order_id,),
                )
                assert cur.fetchone()[1] == "HOAN_TAT"
        finally:
            # The test must not leave fixtures, functions, or tables behind.
            conn.rollback()


def _expect_sales_error(conn, statement, params, message):
    import psycopg

    try:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(statement, params)
    except (psycopg.errors.RaiseException, psycopg.errors.InsufficientPrivilege):
        return
    raise AssertionError(message)


def test_sales_validation_rules_and_price_snapshot(database_url):
    objects = (SALES / "sales_objects.sql").read_text(encoding="utf-8")
    with _sales_isolated_connection(database_url) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE OR REPLACE FUNCTION fn_check_employee_permission(
                        employee_id text, permission text, branch_id text, occurred_at timestamptz
                    ) RETURNS TABLE(allowed boolean, reason_code text)
                    LANGUAGE sql AS $fn$ SELECT true, NULL::text $fn$;
                    """
                )
                cur.execute(objects)
                cur.execute(
                    """
                    INSERT INTO chi_nhanh
                    (ma_cn,ten_cn,dia_chi_cn,sdt_cn,ngay_khai_truong,trang_thai_cn,ma_nv_phu_trach)
                    VALUES ('CN_SALES_EDGE','Sales edge','Test address','0900000010',
                            CURRENT_DATE,'HOAT_DONG','NV_SALES_EDGE');
                    INSERT INTO nhan_vien
                    (ma_nv,ho_ten,sdt_nv,email_nv,ngay_vao_lam,trang_thai_nv,chuc_vu,
                     luong_ca_nhan,ma_cn)
                    VALUES ('NV_SALES_EDGE','Sales edge tester','0900000011','sales-edge@example.test',
                            CURRENT_DATE,'DANG_LAM','THU_NGAN',0,'CN_SALES_EDGE');
                    INSERT INTO san_pham
                    (ma_sp,ten_mon,kich_co,loai_sp,trang_thai_sp,gia_ban)
                    VALUES
                    ('SP_EDGE_DRINK','Edge drink','M','DO_UONG','DANG_BAN',100),
                    ('SP_EDGE_FOOD','Edge food','M','DO_AN_VAT','DANG_BAN',50),
                    ('SP_EDGE_TOPPING','Edge topping','M','TOPPING','DANG_BAN',20);
                    """
                )

                _expect_sales_error(
                    conn,
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_EDGE','NV_SALES_EDGE','GIAO_HANG','{}'::jsonb
                    )
                    """,
                    (),
                    "delivery draft without customer details was accepted",
                )
                _expect_sales_error(
                    conn,
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_EDGE','NV_SALES_EDGE','MANG_DI',
                        '{"unexpected":"value"}'::jsonb
                    )
                    """,
                    (),
                    "unknown customer field was accepted",
                )

                for customer_json in (
                    '{"name":true}',
                    '{"phone":123}',
                    '{"delivery_address":{}}',
                    '{"name":"   ","phone":"   ","delivery_address":"   "}',
                    '{"name":"\\t","phone":"\\n","delivery_address":"\\r\\t"}',
                ):
                    _expect_sales_error(
                        conn,
                        """
                        SELECT * FROM fn_sales_create_draft(
                            'CN_SALES_EDGE','NV_SALES_EDGE','GIAO_HANG',%s::jsonb
                        )
                        """,
                        (customer_json,),
                        f"invalid customer payload was accepted: {customer_json}",
                    )
                _expect_sales_error(
                    conn,
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_EDGE','NV_SALES_EDGE','MANG_DI',
                        jsonb_build_object('name', repeat('x', 121))
                    )
                    """,
                    (),
                    "customer name longer than 120 characters was accepted",
                )
                _expect_sales_error(
                    conn,
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_EDGE','NV_SALES_EDGE','MANG_DI',
                        jsonb_build_object('phone', repeat('1', 21))
                    )
                    """,
                    (),
                    "customer phone longer than 20 characters was accepted",
                )

                cur.execute(
                    """
                    CREATE OR REPLACE FUNCTION fn_check_employee_permission(
                        employee_id text, permission text, branch_id text, occurred_at timestamptz
                    ) RETURNS TABLE(allowed boolean, reason_code text)
                    LANGUAGE sql AS $fn$ SELECT false, 'PERMISSION_DENIED'::text $fn$;
                    """
                )
                _expect_sales_error(
                    conn,
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_EDGE','NV_SALES_EDGE','MANG_DI','{}'::jsonb
                    )
                    """,
                    (),
                    "draft creation without permission was accepted",
                )
                cur.execute(
                    """
                    CREATE OR REPLACE FUNCTION fn_check_employee_permission(
                        employee_id text, permission text, branch_id text, occurred_at timestamptz
                    ) RETURNS TABLE(allowed boolean, reason_code text)
                    LANGUAGE sql AS $fn$ SELECT true, NULL::text $fn$;
                    """
                )

                cur.execute(
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_EDGE','NV_SALES_EDGE','MANG_DI','{}'::jsonb
                    )
                    """
                )
                empty_order_id = cur.fetchone()[0]

                cur.execute(
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_EDGE','NV_SALES_EDGE','GIAO_HANG',
                        '{"name":"Valid Name","phone":"0901234567","delivery_address":"Valid Address"}'::jsonb
                    )
                    """
                )
                delivery_order_id = cur.fetchone()[0]
                _expect_sales_error(
                    conn,
                    """
                    SELECT * FROM fn_sales_update_order(
                        %s,NULL,NULL,NULL,
                        '{"name":"\\t","phone":"\\n","delivery_address":"\\r"}'::jsonb
                    )
                    """,
                    (delivery_order_id,),
                    "delivery update accepted whitespace-only customer fields",
                )
                cur.execute(
                    "SELECT ten_khach,sdt_khach,dia_chi_nhan FROM don_hang WHERE ma_don=%s",
                    (delivery_order_id,),
                )
                assert cur.fetchone() == ("Valid Name", "0901234567", "Valid Address")

                _expect_sales_error(
                    conn,
                    """
                    SELECT * FROM fn_sales_update_order(
                        %s,NULL,NULL,NULL,'{"name":false}'::jsonb
                    )
                    """,
                    (empty_order_id,),
                    "update_order accepted a non-string customer field",
                )
                cur.execute(
                    "SELECT ten_khach FROM don_hang WHERE ma_don=%s",
                    (empty_order_id,),
                )
                assert cur.fetchone()[0] is None
                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_confirm_order(%s,'NV_SALES_EDGE')",
                    (empty_order_id,),
                    "empty order without a main item was confirmed",
                )

                cur.execute(
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_EDGE','NV_SALES_EDGE','MANG_DI','{}'::jsonb
                    )
                    """
                )
                order_id = cur.fetchone()[0]

                cur.execute(
                    """
                    SELECT * FROM fn_sales_add_line(
                        %s,'SP_EDGE_FOOD',2,NULL,NULL
                    )
                    """,
                    (order_id,),
                )
                food_line = cur.fetchone()[1]
                cur.execute(
                    """
                    SELECT * FROM fn_sales_add_line(
                        %s,'SP_EDGE_DRINK',1,NULL,NULL
                    )
                    """,
                    (order_id,),
                )
                drink_line = cur.fetchone()[1]

                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_add_line(%s,'SP_EDGE_TOPPING',1,%s,NULL)",
                    (order_id, food_line),
                    "topping attached to a non-drink item was accepted",
                )
                cur.execute(
                    """
                    SELECT * FROM fn_sales_add_line(
                        %s,'SP_EDGE_TOPPING',1,%s,NULL
                    )
                    """,
                    (order_id, drink_line),
                )
                topping_line = cur.fetchone()[1]
                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_add_line(%s,'SP_EDGE_TOPPING',1,%s,NULL)",
                    (order_id, topping_line),
                    "nested topping was accepted",
                )
                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_delete_line(%s,%s)",
                    (order_id, drink_line),
                    "parent drink with an existing topping was deleted",
                )
                cur.execute(
                    "SELECT * FROM fn_sales_delete_line(%s,%s)",
                    (order_id, topping_line),
                )
                cur.execute(
                    "SELECT * FROM fn_sales_delete_line(%s,%s)",
                    (order_id, drink_line),
                )

                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_update_line(%s,%s,0,NULL)",
                    (order_id, food_line),
                    "zero quantity was accepted",
                )
                _expect_sales_error(
                    conn,
                    """
                    SELECT * FROM fn_sales_update_order(
                        %s,NULL,'PHAN_TRAM',101,NULL
                    )
                    """,
                    (order_id,),
                    "discount percentage above 100 was accepted",
                )

                # Confirmation snapshots the current catalog price. Later catalog
                # changes must not rewrite the confirmed order line.
                cur.execute(
                    "UPDATE san_pham SET gia_ban=60 WHERE ma_sp='SP_EDGE_FOOD'"
                )
                cur.execute(
                    """
                    SELECT * FROM fn_sales_update_order(
                        %s,NULL,'SO_TIEN',500,NULL
                    )
                    """,
                    (order_id,),
                )
                fixed_discount = cur.fetchone()
                assert fixed_discount[-2] == 100
                assert fixed_discount[-1] == 0

                cur.execute(
                    """
                    SELECT * FROM fn_sales_update_order(
                        %s,NULL,'PHAN_TRAM',10,NULL
                    )
                    """,
                    (order_id,),
                )
                assert cur.fetchone()[-1] == 90

                cur.execute(
                    "SELECT * FROM fn_sales_confirm_order(%s,'NV_SALES_EDGE')",
                    (order_id,),
                )
                confirmation = cur.fetchone()
                assert confirmation[1] == "DA_XAC_NHAN"
                assert confirmation[-3:] == (120, 12, 108)

                cur.execute(
                    "UPDATE san_pham SET gia_ban=70 WHERE ma_sp='SP_EDGE_FOOD'"
                )
                cur.execute(
                    "SELECT don_gia_chot FROM dong_don WHERE ma_don=%s AND so_dong=%s",
                    (order_id, food_line),
                )
                assert cur.fetchone()[0] == 60

                cur.execute(
                    "SELECT * FROM fn_sales_pay_order(%s,'TIEN_MAT',NULL)",
                    (order_id,),
                )
                assert cur.fetchone()[1] == "DA_THANH_TOAN"

                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_update_line(%s,%s,1,NULL)",
                    (order_id, food_line),
                    "paid order line was editable",
                )
                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_delete_line(%s,%s)",
                    (order_id, food_line),
                    "paid order line was deletable",
                )
                _expect_sales_error(
                    conn,
                    """
                    SELECT * FROM fn_sales_update_order(
                        %s,NULL,'SO_TIEN',5,NULL
                    )
                    """,
                    (order_id,),
                    "paid order header was editable",
                )
                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_change_status(%s,'HUY','NV_SALES_EDGE')",
                    (order_id,),
                    "paid order was cancelled without a refund workflow",
                )
                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_change_status(%s,'HOAN_TAT','NV_SALES_EDGE')",
                    (order_id,),
                    "unprepared order was moved directly to completed",
                )
        finally:
            conn.rollback()


def test_sales_payment_lock_with_two_connections(database_url):
    """Hai connection tranh cùng đơn: người chờ đọc trạng thái sau commit và không trả lần hai."""

    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    import time
    from uuid import uuid4

    import psycopg

    schema = f"sales_concurrency_{uuid4().hex}"
    order_id = None
    branch_id = "CN_SALES_LOCK"
    employee_id = "NV_SALES_LOCK"
    product_id = "SP_SALES_LOCK"
    inventory_first_product = "SP_SALES_INV_FIRST"
    sales_first_product = "SP_SALES_SALES_FIRST"
    inventory_first_order = None
    sales_first_order = None
    schema_sql = f'"{schema}"'

    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema_sql}")

    try:
        objects = (SALES / "sales_objects.sql").read_text(encoding="utf-8")
        with psycopg.connect(database_url) as setup_conn:
            setup_conn.execute(f"SET search_path TO {schema_sql}")
            setup_conn.execute("SET statement_timeout = '8s'")
            with setup_conn.cursor() as cur:
                for migration_name in (
                    "001_create_tables.sql",
                    "002_base_constraints.sql",
                    "003_review_schema_alignment.sql",
                ):
                    migration_sql = (ROOT / "database/migrations" / migration_name).read_text(
                        encoding="utf-8"
                    )
                    cur.execute(migration_sql, prepare=False)
                cur.execute(
                    """
                    CREATE FUNCTION fn_check_employee_permission(
                        employee_id text, permission text, branch_id text, occurred_at timestamptz
                    ) RETURNS TABLE(allowed boolean, reason_code text)
                    LANGUAGE sql AS $fn$ SELECT true, NULL::text $fn$;
                    """
                )
                cur.execute(objects)
                cur.execute(
                    """
                    INSERT INTO chi_nhanh
                    (ma_cn,ten_cn,dia_chi_cn,sdt_cn,ngay_khai_truong,trang_thai_cn,ma_nv_phu_trach)
                    VALUES (%s,'Sales lock','Test address','0900000020',
                            CURRENT_DATE,'HOAT_DONG',%s)
                    """,
                    (branch_id, employee_id),
                )
                cur.execute(
                    """
                    INSERT INTO nhan_vien
                    (ma_nv,ho_ten,sdt_nv,email_nv,ngay_vao_lam,trang_thai_nv,chuc_vu,
                     luong_ca_nhan,ma_cn)
                    VALUES (%s,'Sales lock tester','0900000021','sales-lock@example.test',
                            CURRENT_DATE,'DANG_LAM','THU_NGAN',0,%s)
                    """,
                    (employee_id, branch_id),
                )
                cur.execute(
                    """
                    INSERT INTO san_pham
                    (ma_sp,ten_mon,kich_co,loai_sp,trang_thai_sp,gia_ban)
                    VALUES (%s,'Lock drink','M','DO_UONG','DANG_BAN',100)
                    """,
                    (product_id,),
                )
                cur.execute(
                    """
                    INSERT INTO san_pham
                    (ma_sp,ten_mon,kich_co,loai_sp,trang_thai_sp,gia_ban)
                    VALUES
                    (%s,'Inventory first snack','M','DO_AN_VAT','DANG_BAN',50),
                    (%s,'Sales first snack','M','DO_AN_VAT','DANG_BAN',50)
                    """,
                    (inventory_first_product, sales_first_product),
                )
                cur.execute(
                    """
                    CREATE FUNCTION fn_test_inventory_change_product_type(p_product_id text)
                    RETURNS void LANGUAGE plpgsql AS $inventory_test$
                    BEGIN
                        PERFORM 1 FROM san_pham WHERE ma_sp=p_product_id FOR UPDATE;
                        IF EXISTS (SELECT 1 FROM dong_don WHERE ma_sp=p_product_id) THEN
                            RAISE EXCEPTION 'Sản phẩm đã có dòng đơn';
                        END IF;
                        UPDATE san_pham SET loai_sp='DO_UONG' WHERE ma_sp=p_product_id;
                    END;
                    $inventory_test$;
                    """,
                )
                cur.execute(
                    """
                    SELECT * FROM fn_sales_create_draft(%s,%s,'MANG_DI','{}'::jsonb)
                    """,
                    (branch_id, employee_id),
                )
                order_id = cur.fetchone()[0]
                cur.execute(
                    "SELECT * FROM fn_sales_add_line(%s,%s,1,NULL,NULL)",
                    (order_id, product_id),
                )
                cur.execute(
                    "SELECT * FROM fn_sales_confirm_order(%s,%s)",
                    (order_id, employee_id),
                )

        first_connection = psycopg.connect(database_url)
        first_connection.execute(f"SET search_path TO {schema_sql}")
        first_connection.execute("SET statement_timeout = '8s'")
        first_pid = first_connection.execute("SELECT pg_backend_pid()").fetchone()[0]

        # Hold the branch/day advisory lock in the first transaction while a
        # second connection attempts to allocate a service number for the same day.
        first_draft = first_connection.execute(
            "SELECT * FROM fn_sales_create_draft(%s,%s,'MANG_DI','{}'::jsonb)",
            (branch_id, employee_id),
        ).fetchone()
        first_service_no = first_draft[1]
        draft_started = Event()
        draft_executor = ThreadPoolExecutor(max_workers=1)

        def create_competing_draft():
            with psycopg.connect(database_url) as competing_connection:
                competing_connection.execute(f"SET search_path TO {schema_sql}")
                competing_connection.execute("SET statement_timeout = '8s'")
                draft_started.set()
                return competing_connection.execute(
                    "SELECT * FROM fn_sales_create_draft(%s,%s,'MANG_DI','{}'::jsonb)",
                    (branch_id, employee_id),
                ).fetchone()

        try:
            competing_draft = draft_executor.submit(create_competing_draft)
            assert draft_started.wait(timeout=3), "competing draft did not start"
            deadline = time.monotonic() + 5
            blocked_on_draft_lock = False
            with psycopg.connect(database_url) as monitor:
                monitor.execute(f"SET search_path TO {schema_sql}")
                while time.monotonic() < deadline:
                    blocked = monitor.execute(
                        """
                        SELECT count(*) FROM pg_stat_activity
                        WHERE pid <> pg_backend_pid()
                          AND wait_event_type='Lock'
                          AND %s = ANY(pg_blocking_pids(pid))
                        """,
                        (first_pid,),
                    ).fetchone()[0]
                    if blocked:
                        blocked_on_draft_lock = True
                        break
                    time.sleep(0.05)
            assert blocked_on_draft_lock, "concurrent draft did not wait for branch/day advisory lock"
            first_connection.commit()
            competing_row = competing_draft.result(timeout=5)
            assert competing_row[1] == first_service_no + 1
            assert competing_row[0] != first_draft[0]
        finally:
            draft_executor.shutdown(wait=True, cancel_futures=True)

        second_started = Event()
        executor = ThreadPoolExecutor(max_workers=1)
        second_payment = None
        try:
            first_connection.execute(
                "SELECT * FROM fn_sales_pay_order(%s,'TIEN_MAT',NULL)",
                (order_id,),
            )

            def attempt_second_payment():
                with psycopg.connect(database_url) as second_connection:
                    second_connection.execute(f"SET search_path TO {schema_sql}")
                    second_connection.execute("SET statement_timeout = '8s'")
                    second_started.set()
                    try:
                        second_connection.execute(
                            "SELECT * FROM fn_sales_pay_order(%s,'TIEN_MAT',NULL)",
                            (order_id,),
                        ).fetchone()
                        return "paid"
                    except psycopg.errors.RaiseException:
                        second_connection.rollback()
                        return "rejected"

            second_payment = executor.submit(attempt_second_payment)
            assert second_started.wait(timeout=3), "second payment did not start"

            deadline = time.monotonic() + 5
            waiting_on_first = False
            with psycopg.connect(database_url) as monitor:
                monitor.execute(f"SET search_path TO {schema_sql}")
                while time.monotonic() < deadline:
                    blocked = monitor.execute(
                        """
                        SELECT count(*)
                        FROM pg_stat_activity
                        WHERE pid <> pg_backend_pid()
                          AND wait_event_type = 'Lock'
                          AND %s = ANY(pg_blocking_pids(pid))
                        """,
                        (first_pid,),
                    ).fetchone()[0]
                    if blocked:
                        waiting_on_first = True
                        break
                    time.sleep(0.05)

            assert waiting_on_first, "second payment did not wait on the first transaction"
            first_connection.commit()
            assert second_payment.result(timeout=5) == "rejected"
            paid_count = first_connection.execute(
                """
                SELECT count(*) FROM don_hang
                WHERE ma_don=%s AND trang_thai_tt='DA_THANH_TOAN'
                """,
                (order_id,),
            ).fetchone()[0]
            assert paid_count == 1

            # Inventory commits the type change first. Sales must wait, reread the
            # updated row, and reject a quantity that is invalid for the new type.
            inventory_first_order = first_connection.execute(
                "SELECT * FROM fn_sales_create_draft(%s,%s,'MANG_DI','{}'::jsonb)",
                (branch_id, employee_id),
            ).fetchone()[0]
            first_connection.commit()

            inventory_connection = psycopg.connect(database_url)
            inventory_connection.execute(f"SET search_path TO {schema_sql}")
            inventory_connection.execute("SET statement_timeout = '8s'")
            inventory_pid = inventory_connection.execute("SELECT pg_backend_pid()").fetchone()[0]
            inventory_connection.execute(
                "UPDATE san_pham SET loai_sp='DO_UONG' WHERE ma_sp=%s",
                (inventory_first_product,),
            )
            sales_started = Event()

            def add_after_inventory_change():
                with psycopg.connect(database_url) as sales_connection:
                    sales_connection.execute(f"SET search_path TO {schema_sql}")
                    sales_connection.execute("SET statement_timeout = '8s'")
                    sales_started.set()
                    try:
                        sales_connection.execute(
                            "SELECT * FROM fn_sales_add_line(%s,%s,2,NULL,NULL)",
                            (inventory_first_order, inventory_first_product),
                        ).fetchone()
                        return "accepted"
                    except psycopg.errors.RaiseException:
                        sales_connection.rollback()
                        return "rejected"

            inventory_executor = ThreadPoolExecutor(max_workers=1)
            try:
                sales_attempt = inventory_executor.submit(add_after_inventory_change)
                assert sales_started.wait(timeout=3), "Sales add_line did not start"
                deadline = time.monotonic() + 5
                blocked_by_inventory = False
                with psycopg.connect(database_url) as monitor:
                    monitor.execute(f"SET search_path TO {schema_sql}")
                    while time.monotonic() < deadline:
                        count = monitor.execute(
                            """
                            SELECT count(*) FROM pg_stat_activity
                            WHERE pid <> pg_backend_pid()
                              AND wait_event_type='Lock'
                              AND %s = ANY(pg_blocking_pids(pid))
                            """,
                            (inventory_pid,),
                        ).fetchone()[0]
                        if count:
                            blocked_by_inventory = True
                            break
                        time.sleep(0.05)
                assert blocked_by_inventory, "Sales did not wait for Inventory's product lock"
                inventory_connection.commit()
                assert sales_attempt.result(timeout=5) == "rejected"
            finally:
                if not inventory_connection.closed:
                    inventory_connection.rollback()
                    inventory_connection.close()
                inventory_executor.shutdown(wait=True, cancel_futures=True)

            # Sales commits its line first. Inventory's FOR UPDATE must wait, then
            # observe the existing order line and reject a product-type change.
            sales_first_order = first_connection.execute(
                "SELECT * FROM fn_sales_create_draft(%s,%s,'MANG_DI','{}'::jsonb)",
                (branch_id, employee_id),
            ).fetchone()[0]
            first_connection.commit()
            first_connection.execute(
                "SELECT * FROM fn_sales_add_line(%s,%s,1,NULL,NULL)",
                (sales_first_order, sales_first_product),
            )
            sales_pid = first_connection.execute("SELECT pg_backend_pid()").fetchone()[0]
            inventory_started = Event()

            def change_after_sales_line():
                with psycopg.connect(database_url) as inventory_after_sales:
                    inventory_after_sales.execute(f"SET search_path TO {schema_sql}")
                    inventory_after_sales.execute("SET statement_timeout = '8s'")
                    inventory_started.set()
                    try:
                        inventory_after_sales.execute(
                            "SELECT fn_test_inventory_change_product_type(%s)",
                            (sales_first_product,),
                        )
                        return "changed"
                    except psycopg.errors.RaiseException:
                        inventory_after_sales.rollback()
                        return "rejected"

            reverse_executor = ThreadPoolExecutor(max_workers=1)
            try:
                inventory_attempt = reverse_executor.submit(change_after_sales_line)
                assert inventory_started.wait(timeout=3), "Inventory update did not start"
                deadline = time.monotonic() + 5
                blocked_by_sales = False
                with psycopg.connect(database_url) as monitor:
                    monitor.execute(f"SET search_path TO {schema_sql}")
                    while time.monotonic() < deadline:
                        count = monitor.execute(
                            """
                            SELECT count(*) FROM pg_stat_activity
                            WHERE pid <> pg_backend_pid()
                              AND wait_event_type='Lock'
                              AND %s = ANY(pg_blocking_pids(pid))
                            """,
                            (sales_pid,),
                        ).fetchone()[0]
                        if count:
                            blocked_by_sales = True
                            break
                        time.sleep(0.05)
                assert blocked_by_sales, "Inventory did not wait for Sales' product lock"
                first_connection.commit()
                assert inventory_attempt.result(timeout=5) == "rejected"
            finally:
                if not first_connection.closed:
                    first_connection.rollback()
                reverse_executor.shutdown(wait=True, cancel_futures=True)

            unchanged_type = first_connection.execute(
                "SELECT loai_sp FROM san_pham WHERE ma_sp=%s",
                (sales_first_product,),
            ).fetchone()[0]
            assert unchanged_type == "DO_AN_VAT"
        finally:
            if not first_connection.closed:
                first_connection.rollback()
                first_connection.close()
            executor.shutdown(wait=True, cancel_futures=True)

    finally:
        # All test objects and fixtures live in this unique schema. Never issue
        # fixture DELETE statements against the default/public schema.
        with psycopg.connect(database_url, autocommit=True) as admin:
            admin.execute(f"DROP SCHEMA IF EXISTS {schema_sql} CASCADE")



def test_sales_payment_method_contract(database_url):
    objects = (SALES / "sales_objects.sql").read_text(encoding="utf-8")
    with _sales_isolated_connection(database_url) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE OR REPLACE FUNCTION fn_check_employee_permission(
                        employee_id text, permission text, branch_id text, occurred_at timestamptz
                    ) RETURNS TABLE(allowed boolean, reason_code text)
                    LANGUAGE sql AS $fn$ SELECT true, NULL::text $fn$;
                    """
                )
                cur.execute(objects)
                cur.execute(
                    """
                    INSERT INTO chi_nhanh
                    (ma_cn,ten_cn,dia_chi_cn,sdt_cn,ngay_khai_truong,trang_thai_cn,ma_nv_phu_trach)
                    VALUES ('CN_SALES_PAY','Sales payment','Test address','0900000030',
                            CURRENT_DATE,'HOAT_DONG','NV_SALES_PAY');
                    INSERT INTO nhan_vien
                    (ma_nv,ho_ten,sdt_nv,email_nv,ngay_vao_lam,trang_thai_nv,chuc_vu,
                     luong_ca_nhan,ma_cn)
                    VALUES ('NV_SALES_PAY','Sales payment tester','0900000031','sales-pay@example.test',
                            CURRENT_DATE,'DANG_LAM','THU_NGAN',0,'CN_SALES_PAY');
                    INSERT INTO san_pham
                    (ma_sp,ten_mon,kich_co,loai_sp,trang_thai_sp,gia_ban)
                    VALUES ('SP_SALES_PAY','Payment drink','M','DO_UONG','DANG_BAN',100);
                    """
                )

                def confirmed_order():
                    cur.execute(
                        """
                        SELECT * FROM fn_sales_create_draft(
                            'CN_SALES_PAY','NV_SALES_PAY','MANG_DI','{}'::jsonb
                        )
                        """
                    )
                    oid = cur.fetchone()[0]
                    cur.execute(
                        "SELECT * FROM fn_sales_add_line(%s,'SP_SALES_PAY',1,NULL,NULL)",
                        (oid,),
                    )
                    cur.execute("SELECT * FROM fn_sales_confirm_order(%s,'NV_SALES_PAY')", (oid,))
                    return oid

                cash_order = confirmed_order()
                invalid_payments = [
                    (None, None),
                    ("CHUYEN_KHOAN", None),
                    ("CHUYEN_KHOAN", ""),
                    ("CHUYEN_KHOAN", "   "),
                    ("CHUYEN_KHOAN", "\t"),
                    ("CHUYEN_KHOAN", "\n"),
                    ("TIEN_MAT", ""),
                    ("TIEN_MAT", "  "),
                    ("TIEN_MAT", "x" * 101),
                    ("CHUYEN_KHOAN", "x" * 101),
                    ("CARD", "REF"),
                    ("tien_mat", "REF"),
                    ("TIEN_MAT ", "REF"),
                    ("CHUYEN_KHOAN ", "REF"),
                    ("X" * 31, "REF"),
                ]
                for method, reference in invalid_payments:
                    _expect_sales_error(
                        conn,
                        "SELECT * FROM fn_sales_pay_order(%s,%s,%s)",
                        (cash_order, method, reference),
                        f"invalid payment accepted: {method!r}, {reference!r}",
                    )
                cur.execute(
                    "SELECT trang_thai_tt,phuong_thuc_tt,ma_tham_chieu FROM don_hang WHERE ma_don=%s",
                    (cash_order,),
                )
                assert cur.fetchone() == ("CHUA_THANH_TOAN", None, None)

                cur.execute(
                    "SELECT * FROM fn_sales_pay_order(%s,'TIEN_MAT',NULL)",
                    (cash_order,),
                )
                assert cur.fetchone()[1] == "DA_THANH_TOAN"

                cash_reference_order = confirmed_order()
                cur.execute(
                    "SELECT * FROM fn_sales_pay_order(%s,'TIEN_MAT','CASH-REF')",
                    (cash_reference_order,),
                )
                assert cur.fetchone()[1] == "DA_THANH_TOAN"

                transfer_order = confirmed_order()
                cur.execute(
                    "SELECT * FROM fn_sales_pay_order(%s,'CHUYEN_KHOAN','BANK-REF')",
                    (transfer_order,),
                )
                assert cur.fetchone()[1] == "DA_THANH_TOAN"
        finally:
            conn.rollback()


def test_sales_cancellation_policy(database_url):
    objects = (SALES / "sales_objects.sql").read_text(encoding="utf-8")
    with _sales_isolated_connection(database_url) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE OR REPLACE FUNCTION fn_check_employee_permission(
                        employee_id text, permission text, branch_id text, occurred_at timestamptz
                    ) RETURNS TABLE(allowed boolean, reason_code text)
                    LANGUAGE sql AS $fn$ SELECT true, NULL::text $fn$;
                    """
                )
                cur.execute(objects)
                cur.execute(
                    """
                    INSERT INTO chi_nhanh
                    (ma_cn,ten_cn,dia_chi_cn,sdt_cn,ngay_khai_truong,trang_thai_cn,ma_nv_phu_trach)
                    VALUES ('CN_SALES_CANCEL','Sales cancel','Test address','0900000040',
                            CURRENT_DATE,'HOAT_DONG','NV_SALES_CANCEL');
                    INSERT INTO nhan_vien
                    (ma_nv,ho_ten,sdt_nv,email_nv,ngay_vao_lam,trang_thai_nv,chuc_vu,
                     luong_ca_nhan,ma_cn)
                    VALUES ('NV_SALES_CANCEL','Sales cancel tester','0900000041','sales-cancel@example.test',
                            CURRENT_DATE,'DANG_LAM','THU_NGAN',0,'CN_SALES_CANCEL');
                    INSERT INTO san_pham
                    (ma_sp,ten_mon,kich_co,loai_sp,trang_thai_sp,gia_ban)
                    VALUES ('SP_SALES_CANCEL','Cancel drink','M','DO_UONG','DANG_BAN',100);
                    """
                )

                cur.execute(
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_CANCEL','NV_SALES_CANCEL','MANG_DI','{}'::jsonb
                    )
                    """
                )
                draft_order = cur.fetchone()[0]
                cur.execute(
                    "SELECT * FROM fn_sales_change_status(%s,'HUY','NV_SALES_CANCEL')",
                    (draft_order,),
                )
                assert cur.fetchone()[1] == "HUY"
                _expect_sales_error(
                    conn,
                    "SELECT * FROM fn_sales_change_status(%s,'HUY','NV_SALES_CANCEL')",
                    (draft_order,),
                    "already cancelled order was cancelled again",
                )

                cur.execute(
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_CANCEL','NV_SALES_CANCEL','MANG_DI','{}'::jsonb
                    )
                    """
                )
                confirmed_order = cur.fetchone()[0]
                cur.execute(
                    "SELECT * FROM fn_sales_add_line(%s,'SP_SALES_CANCEL',1,NULL,NULL)",
                    (confirmed_order,),
                )
                cur.execute(
                    "SELECT * FROM fn_sales_confirm_order(%s,'NV_SALES_CANCEL')",
                    (confirmed_order,),
                )
                cur.execute(
                    "SELECT * FROM fn_sales_change_status(%s,'HUY','NV_SALES_CANCEL')",
                    (confirmed_order,),
                )
                assert cur.fetchone()[1] == "HUY"

                cur.execute(
                    """
                    SELECT * FROM fn_sales_create_draft(
                        'CN_SALES_CANCEL','NV_SALES_CANCEL','MANG_DI','{}'::jsonb
                    )
                    """
                )
                paid_order = cur.fetchone()[0]
                cur.execute(
                    "SELECT * FROM fn_sales_add_line(%s,'SP_SALES_CANCEL',1,NULL,NULL)",
                    (paid_order,),
                )
                cur.execute(
                    "SELECT * FROM fn_sales_confirm_order(%s,'NV_SALES_CANCEL')",
                    (paid_order,),
                )
                cur.execute(
                    "SELECT * FROM fn_sales_pay_order(%s,'TIEN_MAT',NULL)",
                    (paid_order,),
                )
                for target in ("HUY",):
                    _expect_sales_error(
                        conn,
                        "SELECT * FROM fn_sales_change_status(%s,%s,'NV_SALES_CANCEL')",
                        (paid_order, target),
                        "paid order cancellation was accepted",
                    )
                cur.execute(
                    "SELECT trang_thai_don,trang_thai_tt FROM don_hang WHERE ma_don=%s",
                    (paid_order,),
                )
                assert cur.fetchone() == ("DA_XAC_NHAN", "DA_THANH_TOAN")

                for source_status in ("DANG_CHE_BIEN", "HOAN_TAT"):
                    cur.execute(
                        """
                        SELECT * FROM fn_sales_create_draft(
                            'CN_SALES_CANCEL','NV_SALES_CANCEL','MANG_DI','{}'::jsonb
                        )
                        """
                    )
                    oid = cur.fetchone()[0]
                    cur.execute(
                        "SELECT * FROM fn_sales_add_line(%s,'SP_SALES_CANCEL',1,NULL,NULL)",
                        (oid,),
                    )
                    cur.execute("SELECT * FROM fn_sales_confirm_order(%s,'NV_SALES_CANCEL')", (oid,))
                    cur.execute("SELECT * FROM fn_sales_pay_order(%s,'TIEN_MAT',NULL)", (oid,))
                    if source_status in ("DANG_CHE_BIEN", "HOAN_TAT"):
                        cur.execute(
                            "SELECT * FROM fn_sales_change_status(%s,'DANG_CHE_BIEN','NV_SALES_CANCEL')",
                            (oid,),
                        )
                    if source_status == "HOAN_TAT":
                        cur.execute(
                            "SELECT * FROM fn_sales_change_status(%s,'HOAN_TAT','NV_SALES_CANCEL')",
                            (oid,),
                        )
                    _expect_sales_error(
                        conn,
                        "SELECT * FROM fn_sales_change_status(%s,'HUY','NV_SALES_CANCEL')",
                        (oid,),
                        f"cancellation from {source_status} was accepted",
                    )
        finally:
            conn.rollback()



def test_sales_transition_timestamps_are_taken_after_row_lock(database_url):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    import time

    import psycopg

    branch_id = "CN_SALES_TIME"
    employee_id = "NV_SALES_TIME"
    product_id = "SP_SALES_TIME"

    with _sales_isolated_connection(database_url) as setup:
        schema = setup.execute("SELECT current_schema()").fetchone()[0]
        schema_options = f"-c search_path={schema}"
        objects = (SALES / "sales_objects.sql").read_text(encoding="utf-8")
        setup.execute(
            """
            CREATE TABLE sales_hr_permission_audit (
                employee_id text NOT NULL,
                occurred_at timestamptz NOT NULL
            );
            CREATE FUNCTION fn_check_employee_permission(
                employee_id text, permission text, branch_id text, occurred_at timestamptz
            ) RETURNS TABLE(allowed boolean, reason_code text)
            LANGUAGE plpgsql AS $permission_audit$
            BEGIN
                INSERT INTO sales_hr_permission_audit VALUES (employee_id, occurred_at);
                RETURN QUERY SELECT true, NULL::text;
            END;
            $permission_audit$;
            """,
            prepare=False,
        )
        setup.execute(objects, prepare=False)
        setup.execute(
            """
            INSERT INTO chi_nhanh
            (ma_cn,ten_cn,dia_chi_cn,sdt_cn,ngay_khai_truong,trang_thai_cn,ma_nv_phu_trach)
            VALUES (%s,'Sales timestamp','Test address','0900000060',
                    CURRENT_DATE,'HOAT_DONG',%s)
            """,
            (branch_id, employee_id),
        )
        setup.execute(
            """
            INSERT INTO nhan_vien
            (ma_nv,ho_ten,sdt_nv,email_nv,ngay_vao_lam,trang_thai_nv,chuc_vu,
             luong_ca_nhan,ma_cn)
            VALUES (%s,'Sales timestamp tester','0900000061','sales-time@example.test',
                    CURRENT_DATE,'DANG_LAM','THU_NGAN',0,%s)
            """,
            (employee_id, branch_id),
        )
        setup.execute(
            """
            INSERT INTO san_pham
            (ma_sp,ten_mon,kich_co,loai_sp,trang_thai_sp,gia_ban)
            VALUES (%s,'Timestamp drink','M','DO_UONG','DANG_BAN',100)
            """,
            (product_id,),
        )
        order_id = setup.execute(
            "SELECT order_id FROM fn_sales_create_draft(%s,%s,'MANG_DI','{}'::jsonb)",
            (branch_id, employee_id),
        ).fetchone()[0]
        setup.execute(
            "SELECT * FROM fn_sales_add_line(%s,%s,1,NULL,NULL)",
            (order_id, product_id),
        )
        setup.commit()

        def execute_after_lock(statement, params):
            blocker = psycopg.connect(database_url, options=schema_options)
            blocker.execute("SET statement_timeout = '8s'")
            blocker.execute("SELECT ma_don FROM don_hang WHERE ma_don=%s FOR UPDATE", (order_id,))
            blocker_pid = blocker.execute("SELECT pg_backend_pid()").fetchone()[0]
            started = Event()
            executor = ThreadPoolExecutor(max_workers=1)

            def worker():
                with psycopg.connect(database_url, options=schema_options) as connection:
                    connection.execute("SET statement_timeout = '8s'")
                    started.set()
                    row = connection.execute(statement, params).fetchone()
                    connection.commit()
                    return row

            future = executor.submit(worker)
            try:
                assert started.wait(timeout=3), "transition worker did not start"
                deadline = time.monotonic() + 5
                blocked = False
                with psycopg.connect(database_url, options=schema_options) as monitor:
                    while time.monotonic() < deadline:
                        count = monitor.execute(
                            """
                            SELECT count(*) FROM pg_stat_activity
                            WHERE pid <> pg_backend_pid()
                              AND wait_event_type='Lock'
                              AND %s = ANY(pg_blocking_pids(pid))
                            """,
                            (blocker_pid,),
                        ).fetchone()[0]
                        if count:
                            blocked = True
                            break
                        time.sleep(0.05)
                assert blocked, "transition did not wait for the held order row lock"
                released_at = blocker.execute("SELECT clock_timestamp()").fetchone()[0]
                blocker.commit()
                return future.result(timeout=8), released_at
            finally:
                blocker.rollback()
                blocker.close()
                executor.shutdown(wait=True, cancel_futures=True)

        confirmed, confirm_released_at = execute_after_lock(
            "SELECT * FROM fn_sales_confirm_order(%s,%s)",
            (order_id, employee_id),
        )
        assert confirmed[2] >= confirm_released_at
        confirm_permission_at = setup.execute(
            "SELECT occurred_at FROM sales_hr_permission_audit ORDER BY occurred_at DESC LIMIT 1"
        ).fetchone()[0]
        assert confirm_permission_at >= confirm_released_at

        paid, pay_released_at = execute_after_lock(
            "SELECT * FROM fn_sales_pay_order(%s,'TIEN_MAT',NULL)",
            (order_id,),
        )
        assert paid[2] >= pay_released_at

        changed, status_released_at = execute_after_lock(
            "SELECT * FROM fn_sales_change_status(%s,'DANG_CHE_BIEN',%s)",
            (order_id, employee_id),
        )
        assert changed[1] == "DANG_CHE_BIEN"
        status_permission_at = setup.execute(
            "SELECT occurred_at FROM sales_hr_permission_audit ORDER BY occurred_at DESC LIMIT 1"
        ).fetchone()[0]
        assert status_permission_at >= status_released_at



def test_sales_schema_fixture_does_not_touch_external_sequence(database_url):
    import psycopg

    sentinel_schema = f"sales_sentinel_{uuid4().hex}"
    quoted_sentinel = f'"{sentinel_schema}"'
    try:
        with psycopg.connect(database_url, autocommit=True) as admin:
            admin.execute(f"CREATE SCHEMA {quoted_sentinel}")
            admin.execute(f"CREATE SEQUENCE {quoted_sentinel}.seq_sales_order_id START WITH 700")
        with _sales_isolated_connection(database_url) as conn:
            current_schema, explicit_schemas = conn.execute(
                "SELECT current_schema(), current_schemas(false)"
            ).fetchone()
            assert current_schema.startswith("sales_test_")
            assert explicit_schemas == [current_schema]
            conn.execute((SALES / "sales_objects.sql").read_text(encoding="utf-8"), prepare=False)
            assert conn.execute("SELECT nextval('seq_sales_order_id')").fetchone()[0] == 1
            external_state = conn.execute(
                f"SELECT last_value,is_called FROM {quoted_sentinel}.seq_sales_order_id"
            ).fetchone()
            assert external_state == (700, False)
        with psycopg.connect(database_url) as verify:
            assert verify.execute(
                f"SELECT last_value,is_called FROM {quoted_sentinel}.seq_sales_order_id"
            ).fetchone() == (700, False)
    finally:
        with psycopg.connect(database_url, autocommit=True) as admin:
            admin.execute(f"DROP SCHEMA IF EXISTS {quoted_sentinel} CASCADE")
