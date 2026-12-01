from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SALES = ROOT / "database/modules/sales"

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
    with psycopg.connect(database_url) as conn:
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
