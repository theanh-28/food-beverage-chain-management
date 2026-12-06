"""Kiểm Sales đi qua API/Executor trên PostgreSQL thay vì gọi function trực tiếp."""

from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import registry
from app.main import app


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database/migrations"
SALES_OBJECTS = ROOT / "database/modules/sales/sales_objects.sql"

SALES_OPERATIONS = {
    "sales.list_orders",
    "sales.order_detail",
    "sales.create_draft",
    "sales.add_line",
    "sales.update_line",
    "sales.delete_line",
    "sales.update_order",
    "sales.confirm_order",
    "sales.pay_order",
    "sales.change_status",
}


def test_all_sales_operations_through_api_and_executor(database_url, monkeypatch):
    schema = f"sales_api_{uuid4().hex}"
    schema_sql = f'"{schema}"'
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema_sql}")

    try:
        isolated_options = f"-c search_path={schema}"
        with psycopg.connect(database_url, options=isolated_options) as setup:
            with setup.cursor() as cur:
                for migration_name in (
                    "001_create_tables.sql",
                    "002_base_constraints.sql",
                    "003_review_schema_alignment.sql",
                ):
                    migration = (MIGRATIONS / migration_name).read_text(encoding="utf-8")
                    cur.execute(migration, prepare=False)

                cur.execute(
                    """
                    CREATE FUNCTION fn_check_employee_permission(
                        employee_id text, permission text, branch_id text, occurred_at timestamptz
                    ) RETURNS TABLE(allowed boolean, reason_code text)
                    LANGUAGE sql AS $fn$ SELECT true, NULL::text $fn$;
                    """
                )
                cur.execute(SALES_OBJECTS.read_text(encoding="utf-8"))
                cur.execute(
                    """
                    INSERT INTO chi_nhanh
                    (ma_cn,ten_cn,dia_chi_cn,sdt_cn,ngay_khai_truong,trang_thai_cn,ma_nv_phu_trach)
                    VALUES ('CN_SALES_API','Sales API','Test address','0900000050',
                            CURRENT_DATE,'HOAT_DONG','NV_SALES_API');
                    INSERT INTO nhan_vien
                    (ma_nv,ho_ten,sdt_nv,email_nv,ngay_vao_lam,trang_thai_nv,chuc_vu,
                     luong_ca_nhan,ma_cn)
                    VALUES ('NV_SALES_API','Sales API tester','0900000051','sales-api@example.test',
                            CURRENT_DATE,'DANG_LAM','THU_NGAN',0,'CN_SALES_API');
                    INSERT INTO san_pham
                    (ma_sp,ten_mon,kich_co,loai_sp,trang_thai_sp,gia_ban)
                    VALUES
                    ('SP_SALES_API_DRINK','API drink','M','DO_UONG','DANG_BAN',100),
                    ('SP_SALES_API_FOOD','API food','M','DO_AN_VAT','DANG_BAN',50),
                    ('SP_SALES_API_LARGE','API large food','M','DO_AN_VAT','DANG_BAN',600000000000.00);
                    """
                )

        # Enable Sales only for this test process. The committed Registry stays PENDING.
        monkeypatch.setattr(
            registry,
            "OPERATIONS",
            tuple(
                replace(operation, status="IMPLEMENTED")
                if operation.id in SALES_OPERATIONS
                else operation
                for operation in registry.OPERATIONS
            ),
        )
        import app.api.operations as api_operations
        import app.db.connection as connection_module

        monkeypatch.setattr(
            api_operations,
            "settings",
            Settings(database_url=database_url, app_mode="database"),
        )
        monkeypatch.setattr(
            connection_module,
            "settings",
            Settings(database_url=database_url, app_mode="database"),
        )

        original_connect = connection_module.connect

        def connect_to_isolated_schema(url):
            return original_connect(url, options=isolated_options)

        monkeypatch.setattr(connection_module, "connect", connect_to_isolated_schema)

        with TestClient(app) as client:
            def call(operation_id, params=None, expected_status=200):
                response = client.post(
                    f"/api/operations/{operation_id}",
                    json={"params": params or {}},
                )
                assert response.status_code == expected_status, response.text
                return response.json()

            listed = call("sales.list_orders", {
                "branch_id": None,
                "date_from": None,
                "date_to": None,
                "status": None,
            })
            assert listed["rows"] == []

            created = call("sales.create_draft", {
                "branch_id": "CN_SALES_API",
                "employee_id": "NV_SALES_API",
                "sales_channel": "MANG_DI",
                "customer": None,
            })
            order_id = created["rows"][0]["order_id"]
            assert created["rows"][0]["order_status"] == "NHAP"

            too_large_quantity = call("sales.add_line", {
                "order_id": order_id,
                "product_id": "SP_SALES_API_DRINK",
                "quantity": 2147483648,
                "parent_line": None,
                "note": None,
            }, expected_status=422)
            assert too_large_quantity["detail"]["code"] == "INVALID_PARAMETERS"

            drink = call("sales.add_line", {
                "order_id": order_id,
                "product_id": "SP_SALES_API_DRINK",
                "quantity": 1,
                "parent_line": None,
                "note": None,
            })
            assert drink["rows"][0]["line_no"] == 1

            food = call("sales.add_line", {
                "order_id": order_id,
                "product_id": "SP_SALES_API_FOOD",
                "quantity": 1,
                "parent_line": None,
                "note": "test",
            })
            food_line = food["rows"][0]["line_no"]

            updated_line = call("sales.update_line", {
                "order_id": order_id,
                "line_no": food_line,
                "quantity": 2,
                "note": "updated",
            })
            assert updated_line["rows"][0]["quantity"] == 2

            deleted_line = call("sales.delete_line", {
                "order_id": order_id,
                "line_no": food_line,
            })
            assert deleted_line["rows"][0]["deleted"] is True

            updated_order = call("sales.update_order", {
                "order_id": order_id,
                "sales_channel": None,
                "discount_type": "PHAN_TRAM",
                "discount_value": 10,
                "customer": None,
            })
            assert updated_order["rows"][0]["amount_due"] == "90.00"

            confirmed = call("sales.confirm_order", {
                "order_id": order_id,
                "employee_id": "NV_SALES_API",
            })
            assert confirmed["rows"][0]["order_status"] == "DA_XAC_NHAN"

            paid = call("sales.pay_order", {
                "order_id": order_id,
                "payment_method": "TIEN_MAT",
                "reference": None,
            })
            assert paid["rows"][0]["payment_status"] == "DA_THANH_TOAN"

            preparing = call("sales.change_status", {
                "order_id": order_id,
                "status": "DANG_CHE_BIEN",
                "employee_id": "NV_SALES_API",
            })
            assert preparing["rows"][0]["order_status"] == "DANG_CHE_BIEN"

            completed = call("sales.change_status", {
                "order_id": order_id,
                "status": "HOAN_TAT",
                "employee_id": "NV_SALES_API",
            })
            assert completed["rows"][0]["order_status"] == "HOAN_TAT"

            detail = call("sales.order_detail", {"order_id": order_id})
            assert len(detail["rows"]) == 1
            assert len(detail["rows"][0]["lines"]) == 1
            assert detail["rows"][0]["lines"][0]["product_id"] == "SP_SALES_API_DRINK"

            listed_after = call("sales.list_orders", {
                "branch_id": "CN_SALES_API",
                "date_from": None,
                "date_to": None,
                "status": "HOAN_TAT",
            })
            assert any(row["order_id"] == order_id for row in listed_after["rows"])

            # Derived order totals are unbounded numeric values; a valid subtotal
            # above numeric(14,2) must remain readable instead of becoming HTTP 500.
            large_order = call("sales.create_draft", {
                "branch_id": "CN_SALES_API",
                "employee_id": "NV_SALES_API",
                "sales_channel": "MANG_DI",
                "customer": None,
            })["rows"][0]["order_id"]
            call("sales.add_line", {
                "order_id": large_order,
                "product_id": "SP_SALES_API_LARGE",
                "quantity": 2,
                "parent_line": None,
                "note": None,
            })
            large_detail = call("sales.order_detail", {"order_id": large_order})
            assert float(large_detail["rows"][0]["merchandise_amount"]) == 1200000000000.0
            rejected_discount = call("sales.update_order", {
                "order_id": large_order,
                "sales_channel": None,
                "discount_type": "SO_TIEN",
                "discount_value": 1000000000000,
                "customer": None,
            }, expected_status=400)
            assert rejected_discount["detail"]["code"] == "BUSINESS_RULE_VIOLATION"
            unchanged_detail = call("sales.order_detail", {"order_id": large_order})
            assert float(unchanged_detail["rows"][0]["merchandise_amount"]) == 1200000000000.0
            assert float(unchanged_detail["rows"][0]["discount_value"]) == 0.0

            # API maps a business exception to HTTP 400 and Executor rolls back the
            # failing operation without changing the previously committed draft.
            empty_draft = call("sales.create_draft", {
                "branch_id": "CN_SALES_API",
                "employee_id": "NV_SALES_API",
                "sales_channel": "MANG_DI",
                "customer": None,
            })["rows"][0]["order_id"]
            rejected = call("sales.confirm_order", {
                "order_id": empty_draft,
                "employee_id": "NV_SALES_API",
            }, expected_status=400)
            assert rejected["detail"]["code"] == "BUSINESS_RULE_VIOLATION"

            with psycopg.connect(database_url, options=isolated_options) as verify:
                state = verify.execute(
                    "SELECT trang_thai_don,trang_thai_tt FROM don_hang WHERE ma_don=%s",
                    (empty_draft,),
                ).fetchone()
                assert state == ("NHAP", "CHUA_THANH_TOAN")
    finally:
        with psycopg.connect(database_url, autocommit=True) as admin:
            admin.execute(f"DROP SCHEMA IF EXISTS {schema_sql} CASCADE")
