"""Nghiệm thu 38 operation qua FastAPI và PostgreSQL thử nghiệm cách ly."""

from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import importlib.util
import shutil
from threading import Event
from time import monotonic
from uuid import uuid4
from zoneinfo import ZoneInfo

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.types.json import Jsonb

from app.api import operations as api_operations
from app.api import system as api_system
from app.config import settings as app_settings
from app.db import connection, registry
from app.main import app


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database/migrations"
BUSINESS_IDS = {operation.id for operation in registry.OPERATIONS if operation.module != "system"}

MIGRATE_SPEC = importlib.util.spec_from_file_location("acceptance_migrate", ROOT / "scripts/migrate.py")
assert MIGRATE_SPEC is not None and MIGRATE_SPEC.loader is not None
migrate = importlib.util.module_from_spec(MIGRATE_SPEC)
MIGRATE_SPEC.loader.exec_module(migrate)


def run_migrations(url, directory=MIGRATIONS):
    previous = migrate.MIGRATIONS
    migrate.MIGRATIONS = directory
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("DATABASE_URL", url)
            migrate.main()
    finally:
        migrate.MIGRATIONS = previous


@pytest.fixture
def acceptance(database_url, monkeypatch):
    schema_name = "business_api_" + uuid4().hex
    url = make_conninfo(database_url, options=f"-csearch_path={schema_name}")
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        try:
            run_migrations(url)
            test_settings = replace(app_settings, database_url=url, app_mode="database")
            monkeypatch.setattr(connection, "settings", test_settings)
            monkeypatch.setattr(api_operations, "settings", test_settings)
            monkeypatch.setattr(api_system, "settings", test_settings)
            yield TestClient(app), url
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))


def operation_caller(client):
    called = set()

    def call(operation_id, params=None, expected=200):
        response = client.post(
            f"/api/operations/{operation_id}", json={"params": params or {}}
        )
        assert response.status_code == expected, response.text
        if expected == 200:
            called.add(operation_id)
            payload = response.json()
            assert payload["operation"] == operation_id
            assert isinstance(payload["rows"], list)
            return payload["rows"]
        return response.json()

    return call, called


def employee(employee_id, branch_id="CN1", manager_id=None):
    return {
        "employee_id": employee_id,
        "name": employee_id,
        "phone": "0900000000",
        "email": f"{employee_id.lower()}@example.test",
        "start_date": "2026-01-01",
        "status": "DANG_LAM",
        "role": "Nhan vien",
        "salary": 123.45,
        "branch_id": branch_id,
        "manager_id": manager_id,
    }


def bootstrap_hr(call, business_day):
    manager = employee("NV1")
    branch = {
        "branch_id": "CN1", "name": "Chi nhanh 1", "address": "Ha Noi",
        "phone": "0900000001", "opened_on": "2026-01-01", "status": "HOAT_DONG",
        "manager": manager,
    }
    assert call("hr.save_branch", {"branch": branch})[0]["manager_id"] == "NV1"
    assert call("hr.list_branches", {"status": "HOAT_DONG"})[0]["branch_id"] == "CN1"

    saved = call("hr.save_employee", {"employee": employee("NV2", manager_id="NV1")})[0]
    assert saved["manager_id"] == "NV1"
    updated = call("hr.save_employee", {"employee": {"employee_id": "NV2", "role": "Kho"}})[0]
    assert updated["name"] == "NV2" and updated["role"] == "Kho"
    assert {row["employee_id"] for row in call("hr.list_employees", {"branch_id": "CN1"})} == {"NV1", "NV2"}

    permissions = [{"permission": "SELL"}, {"permission": "NHAP_HANG"}]
    assert call("hr.save_permissions", {"employee_id": "NV1", "permissions": permissions})[0]["permission_count"] == 2
    assert {row["permission"] for row in call("hr.list_permissions", {"employee_id": "NV1"})} == {"SELL", "NHAP_HANG"}
    detail = call("hr.employee_detail", {"employee_id": "NV1"})[0]
    assert set(detail["permissions"]) == {"SELL", "NHAP_HANG"}

    shift = {
        "employee_id": "NV1", "branch_id": "CN1", "work_date": business_day,
        "start_time": "00:00", "end_time": "23:59:59", "task": "Ban va nhap hang",
    }
    assignment = call("hr.save_assignment", {"assignment": shift})[0]
    assert assignment["assignment_no"] == 1
    assignment = call(
        "hr.save_assignment",
        {"assignment": {"employee_id": "NV1", "assignment_no": 1, "task": "Ca nghiem thu"}},
    )[0]
    assert assignment["task"] == "Ca nghiem thu"
    listed = call(
        "hr.list_assignments",
        {"employee_id": "NV1", "branch_id": "CN1", "work_date": business_day},
    )
    assert len(listed) == 1 and listed[0]["task"] == "Ca nghiem thu"
    tree = call("hr.management_tree", {"employee_id": "NV1"})
    assert [(row["employee_id"], row["depth"], row["path"]) for row in tree] == [
        ("NV1", 0, ["NV1"]), ("NV2", 1, ["NV1", "NV2"]),
    ]


def bootstrap_inventory(call, now_iso, business_day):
    for code, name in [("NL1", "Tra"), ("NL2", "Sua")]:
        saved = call(
            "inventory.save_ingredient",
            {"ingredient": {"ingredient_id": code, "name": name, "unit": "g", "status": "DANG_DUNG"}},
        )[0]
        assert saved["ingredient_id"] == code
    updated = call("inventory.save_ingredient", {"ingredient": {"ingredient_id": "NL2", "storage": "Kho mat"}})[0]
    assert updated["storage"] == "Kho mat"
    assert len(call("inventory.list_ingredients", {"status": "DANG_DUNG"})) == 2

    products = [
        ("SP1", "Tra sua", "DO_UONG", 15.25),
        ("TP1", "Topping", "TOPPING", 2.10),
        ("SPX", "Mon xoa", "DO_AN_VAT", 3.00),
    ]
    for code, name, kind, price in products:
        saved = call(
            "inventory.save_product",
            {"product": {"product_id": code, "name": name, "size": "M", "type": kind, "price": price, "status": "DANG_BAN"}},
        )[0]
        assert saved["product_id"] == code
    updated = call("inventory.save_product", {"product": {"product_id": "SP1", "description": "Updated"}})[0]
    assert updated["description"] == "Updated" and updated["name"] == "Tra sua"
    assert len(call("inventory.list_products", {"status": "DANG_BAN"})) == 3

    recipes = {
        "SP1": [{"ingredient_id": "NL1", "quantity": 1.250}],
        "TP1": [
            {"ingredient_id": "NL1", "quantity": 0.125},
            {"ingredient_id": "NL2", "quantity": 0.333},
        ],
        "SPX": [{"ingredient_id": "NL2", "quantity": 0.500}],
    }
    for product_id, lines in recipes.items():
        assert call("inventory.save_recipe", {"product_id": product_id, "lines": lines})[0]["line_count"] == len(lines)
    detail = call("inventory.product_detail", {"product_id": "TP1"})
    assert {row["quantity"] for row in detail} == {"0.125", "0.333"}

    supplier = {
        "supplier_id": "NCC1", "name": "Nha cung cap", "phone": "0900000002",
        "email": "ncc@example.test", "address": "Ha Noi", "status": "HOP_TAC",
    }
    assert call("inventory.save_supplier", {"supplier": supplier})[0]["supplier_id"] == "NCC1"
    assert call("inventory.save_supplier", {"supplier": {"supplier_id": "NCC1", "email": None}})[0]["email"] is None
    assert call("inventory.list_suppliers", {"status": "HOP_TAC"})[0]["supplier_id"] == "NCC1"

    receipt = {"supplier_id": "NCC1", "branch_id": "CN1", "employee_id": "NV2", "received_at": now_iso, "note": "denied"}
    denied = call(
        "inventory.create_receipt",
        {"receipt": receipt, "lines": [{"ingredient_id": "NL1", "quantity": 1.000, "unit_price": 1.25}]},
        expected=400,
    )
    assert denied["detail"]["code"] == "BUSINESS_RULE_VIOLATION"
    receipt["employee_id"] = "NV1"
    receipt["note"] = "accepted"
    lines = [
        {"ingredient_id": "NL1", "quantity": 100.000, "unit_price": 1.25},
        {"ingredient_id": "NL2", "quantity": 50.000, "unit_price": 2.50},
    ]
    created = call("inventory.create_receipt", {"receipt": receipt, "lines": lines})[0]
    assert created["line_count"] == 2
    receipt_id = created["receipt_id"]
    listed = call("inventory.list_receipts", {"branch_id": "CN1", "date_from": business_day, "date_to": business_day})
    assert [row["receipt_id"] for row in listed] == [receipt_id]
    detail = call("inventory.receipt_detail", {"receipt_id": receipt_id})[0]
    assert len(detail["lines"]) == 2
    assert detail["lines"][0]["unit_price"] == "1.25"
    assert detail["lines"][0]["quantity"] == "100.000"
    return receipt_id


def test_all_38_business_operations_through_real_backend(acceptance):
    client, _ = acceptance
    call, called = operation_caller(client)
    now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))
    business_day = now.date().isoformat()
    bootstrap_hr(call, business_day)
    bootstrap_inventory(call, now.isoformat(), business_day)

    before = {row["ingredient_id"]: row for row in call("inventory.list_stock", {"branch_id": "CN1"})}
    assert Decimal(str(before["NL1"]["quantity_remaining"])) == Decimal("100.000")
    assert call(
        "inventory.update_threshold",
        {"branch_id": "CN1", "ingredient_id": "NL1", "minimum_threshold": "99.000"},
    )[0]["minimum_threshold"] == "99.000"

    order = call(
        "sales.create_draft",
        {"branch_id": "CN1", "employee_id": "NV1", "sales_channel": "TAI_CHO", "customer": None},
    )[0]
    order_id = order["order_id"]
    assert order_id == "D0000000000000000001"
    main = call(
        "sales.add_line",
        {"order_id": order_id, "product_id": "SP1", "quantity": 1, "parent_line": None, "note": None},
    )[0]
    parent_line = main["line_no"]
    topping = call(
        "sales.add_line",
        {"order_id": order_id, "product_id": "TP1", "quantity": 2, "parent_line": parent_line, "note": None},
    )[0]
    rejected = call("sales.delete_line", {"order_id": order_id, "line_no": parent_line}, expected=400)
    assert rejected["detail"]["code"] == "BUSINESS_RULE_VIOLATION"
    updated_line = call(
        "sales.update_line",
        {"order_id": order_id, "line_no": parent_line, "quantity": None, "note": "it duong"},
    )[0]
    assert set(updated_line) == {
        "order_id", "line_no", "product_id", "quantity", "parent_line", "order_status",
    }
    assert updated_line["quantity"] == 1 and "note" not in updated_line
    disposable = call(
        "sales.add_line",
        {"order_id": order_id, "product_id": "SPX", "quantity": 1, "parent_line": None, "note": None},
    )[0]
    assert call("sales.delete_line", {"order_id": order_id, "line_no": disposable["line_no"]})[0]["deleted"] is True
    updated_order = call(
        "sales.update_order",
        {
            "order_id": order_id, "sales_channel": "MANG_DI", "discount_type": "SO_TIEN",
            "discount_value": "5.25", "customer": {"name": "Khach", "phone": "0909", "delivery_address": None},
        },
    )[0]
    assert updated_order["amount_due"] == "14.20"
    listed = call(
        "sales.list_orders",
        {"branch_id": "CN1", "date_from": business_day, "date_to": business_day, "status": "NHAP"},
    )
    assert [row["order_id"] for row in listed] == [order_id]
    assert call("sales.confirm_order", {"order_id": order_id, "employee_id": "NV1"})[0]["order_status"] == "DA_XAC_NHAN"
    detail = call("sales.order_detail", {"order_id": order_id})[0]
    assert len(detail["lines"]) == 2
    main_detail = next(line for line in detail["lines"] if line["line_no"] == parent_line)
    assert main_detail["note"] == "it duong"
    assert main_detail["quantity"] == 1
    assert main_detail["unit_price"] == "15.25"
    assert detail["merchandise_amount"] == "19.45"
    assert detail["amount_due"] == "14.20"
    paid = call("sales.pay_order", {"order_id": order_id, "payment_method": "TIEN_MAT", "reference": None})[0]
    assert paid["amount_due"] == "14.20"

    unchanged = {row["ingredient_id"]: row for row in call("inventory.list_stock", {"branch_id": "CN1"})}
    assert Decimal(str(unchanged["NL1"]["quantity_remaining"])) == Decimal("100.000")
    assert call("sales.change_status", {"order_id": order_id, "status": "DANG_CHE_BIEN", "employee_id": "NV1"})[0]["order_status"] == "DANG_CHE_BIEN"
    assert call("sales.change_status", {"order_id": order_id, "status": "HOAN_TAT", "employee_id": "NV1"})[0]["order_status"] == "HOAN_TAT"

    stock = {row["ingredient_id"]: row for row in call("inventory.list_stock", {"branch_id": "CN1"})}
    assert Decimal(str(stock["NL1"]["quantity_consumed"])) == Decimal("1.500")
    assert Decimal(str(stock["NL1"]["quantity_remaining"])) == Decimal("98.500")
    assert Decimal(str(stock["NL2"]["quantity_consumed"])) == Decimal("0.666")
    low = call("inventory.low_stock", {"branch_id": "CN1"})
    assert [row["ingredient_id"] for row in low] == ["NL1"]
    assert low[0]["below_threshold"] is True

    dashboard = call("analytics.dashboard", {"branch_id": "CN1", "date_from": business_day, "date_to": business_day})[0]
    assert Decimal(str(dashboard["revenue"])) == Decimal("14.20")
    assert dashboard["order_count"] == 1 and dashboard["low_stock_count"] == 1
    assert dashboard["top_product_id"] == "TP1"
    for grouping, field in [("day", "period"), ("branch", "branch_id"), ("sales_channel", "sales_channel")]:
        rows = call(
            "analytics.revenue",
            {"branch_id": "CN1", "date_from": business_day, "date_to": business_day, "group_by": grouping},
        )
        assert Decimal(str(rows[0]["revenue"])) == Decimal("14.20") and rows[0][field] is not None
    top = call("analytics.top_products", {"branch_id": "CN1", "date_from": business_day, "date_to": business_day})
    assert {(row["product_id"], row["quantity_sold"], Decimal(str(row["merchandise_amount"])), row["rank"]) for row in top} == {
        ("TP1", 2, Decimal("4.20"), 1), ("SP1", 1, Decimal("15.25"), 2),
    }
    flow = {row["ingredient_id"]: row for row in call(
        "analytics.inventory_flow", {"branch_id": "CN1", "date_from": business_day, "date_to": business_day}
    )}
    assert Decimal(str(flow["NL1"]["received"])) == Decimal("100.000")
    assert Decimal(str(flow["NL1"]["consumed"])) == Decimal("1.500")
    assert Decimal(str(flow["NL1"]["remaining"])) == Decimal("98.500")
    assert flow["NL1"]["unit"] == "g"

    assert called == BUSINESS_IDS, f"Missing API acceptance: {sorted(BUSINESS_IDS - called)}"
    assert len(called) == 38
    assert topping["parent_line"] == parent_line


def test_api_contract_preview_errors_and_registry_metadata(acceptance, monkeypatch):
    client, url = acceptance
    operations = [operation for operation in registry.OPERATIONS if operation.id in BUSINESS_IDS]
    assert len(operations) == 38
    assert all(operation.status == "IMPLEMENTED" for operation in operations)
    status = client.get("/api/system/status").json()["operations"]
    business_status = [item for item in status if item["module"] != "system"]
    assert len(business_status) == 38
    assert all(item["status"] == "IMPLEMENTED" for item in business_status)
    assert all((ROOT / operation.path).is_file() for operation in operations)
    assert client.get("/api/operations/sales.create_draft").status_code == 405
    assert client.post("/api/operations/not.registered", json={"params": {}}).status_code == 404
    invalid = client.post("/api/operations/sales.create_draft", json={"params": {}})
    assert invalid.status_code == 422 and invalid.json()["detail"]["code"] == "INVALID_PARAMETERS"
    unknown = client.post(
        "/api/operations/inventory.list_products", json={"params": {"unknown": 1}}
    )
    assert unknown.status_code == 422
    preview = replace(app_settings, database_url=url, app_mode="preview")
    monkeypatch.setattr(api_operations, "settings", preview)
    before = client.post("/api/operations/hr.list_branches", json={"params": {}})
    assert before.status_code == 501 and before.json()["detail"]["code"] == "PREVIEW_SQL_DISABLED"


def test_large_numeric_precision_is_preserved_as_decimal_string(acceptance):
    client, url = acceptance
    call, _ = operation_caller(client)
    today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date().isoformat()
    bootstrap_hr(call, today)
    call(
        "inventory.save_ingredient",
        {"ingredient": {"ingredient_id": "NL1", "name": "NL1", "unit": "g", "status": "DANG_DUNG"}},
    )
    call(
        "inventory.save_product",
        {"product": {"product_id": "BIG", "name": "Big", "size": "M", "type": "DO_AN_VAT", "price": 999999999999.99, "status": "DANG_BAN"}},
    )
    call("inventory.save_recipe", {"product_id": "BIG", "lines": [{"ingredient_id": "NL1", "quantity": 1.234}]})
    order_id = call(
        "sales.create_draft",
        {"branch_id": "CN1", "employee_id": "NV1", "sales_channel": "TAI_CHO", "customer": None},
    )[0]["order_id"]
    call(
        "sales.add_line",
        {"order_id": order_id, "product_id": "BIG", "quantity": 10001, "parent_line": None, "note": None},
    )
    call("sales.confirm_order", {"order_id": order_id, "employee_id": "NV1"})
    api_total = call("sales.order_detail", {"order_id": order_id})[0]["merchandise_amount"]
    with psycopg.connect(url) as conn:
        database_total = conn.execute(
            "SELECT merchandise_amount FROM fn_calculate_order_totals(%s)", (order_id,)
        ).fetchone()[0]
    assert database_total == Decimal("10000999999999899.99")
    assert api_total == "10000999999999899.99"
    assert Decimal(api_total) == database_total


def database_url_for(base_url, database):
    values = conninfo_to_dict(base_url)
    values["dbname"] = database
    values.pop("options", None)
    return make_conninfo(**values)


def test_readiness_distinguishes_foundation_from_business(database_url, tmp_path, monkeypatch):
    admin_values = conninfo_to_dict(database_url)
    admin_values.pop("options", None)
    admin_url = make_conninfo(**admin_values)
    empty_name = "ready_empty_" + uuid4().hex
    foundation_name = "ready_foundation_" + uuid4().hex
    pre005_name = "ready_pre005_" + uuid4().hex
    pre006_name = "ready_pre006_" + uuid4().hex
    business_name = "ready_business_" + uuid4().hex
    foundation_url = database_url_for(database_url, foundation_name)
    pre005_url = database_url_for(database_url, pre005_name)
    pre006_url = database_url_for(database_url, pre006_name)
    business_url = database_url_for(database_url, business_name)
    with psycopg.connect(admin_url, autocommit=True) as admin:
        for name in (empty_name, foundation_name, pre005_name, pre006_name, business_name):
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            foundation_dir = tmp_path / "foundation"
            foundation_dir.mkdir()
            for number in range(1, 4):
                source = next(MIGRATIONS.glob(f"{number:03d}_*.sql"))
                shutil.copyfile(source, foundation_dir / source.name)
            run_migrations(foundation_url, foundation_dir)
            pre005_dir = tmp_path / "pre005"
            pre005_dir.mkdir()
            for number in range(1, 5):
                source = next(MIGRATIONS.glob(f"{number:03d}_*.sql"))
                shutil.copyfile(source, pre005_dir / source.name)
            run_migrations(pre005_url, pre005_dir)
            pre006_dir = tmp_path / "pre006"
            pre006_dir.mkdir()
            for number in range(1, 6):
                source = next(MIGRATIONS.glob(f"{number:03d}_*.sql"))
                shutil.copyfile(source, pre006_dir / source.name)
            run_migrations(pre006_url, pre006_dir)
            run_migrations(business_url)

            client = TestClient(app)
            empty_settings = replace(app_settings, database_url=database_url_for(database_url, empty_name), app_mode="database")
            monkeypatch.setattr(connection, "settings", empty_settings)
            monkeypatch.setattr(api_system, "settings", empty_settings)
            empty_ready = client.get("/ready")
            assert empty_ready.status_code == 503
            assert empty_ready.json()["detail"]["code"] == "SCHEMA_INCOMPLETE"
            foundation_settings = replace(app_settings, database_url=foundation_url, app_mode="database")
            monkeypatch.setattr(connection, "settings", foundation_settings)
            monkeypatch.setattr(api_system, "settings", foundation_settings)
            foundation_ready = client.get("/ready")
            pre005_settings = replace(app_settings, database_url=pre005_url, app_mode="database")
            monkeypatch.setattr(connection, "settings", pre005_settings)
            monkeypatch.setattr(api_system, "settings", pre005_settings)
            pre005_ready = client.get("/ready")
            pre006_settings = replace(app_settings, database_url=pre006_url, app_mode="database")
            monkeypatch.setattr(connection, "settings", pre006_settings)
            monkeypatch.setattr(api_system, "settings", pre006_settings)
            pre006_ready = client.get("/ready")
            business_settings = replace(app_settings, database_url=business_url, app_mode="database")
            monkeypatch.setattr(connection, "settings", business_settings)
            monkeypatch.setattr(api_system, "settings", business_settings)
            business_ready = client.get("/ready")
            assert foundation_ready.status_code == 503
            assert foundation_ready.json()["detail"]["code"] == "BUSINESS_SCHEMA_INCOMPLETE"
            assert pre005_ready.status_code == 503
            assert pre005_ready.json()["detail"]["code"] == "BUSINESS_SCHEMA_INCOMPLETE"
            assert pre006_ready.status_code == 503
            assert pre006_ready.json()["detail"]["code"] == "BUSINESS_SCHEMA_INCOMPLETE"
            assert business_ready.status_code == 200
            assert business_ready.json() == {"status": "ready", "database": "connected", "business_table_count": 13}

            unavailable = replace(app_settings, database_url="postgresql://x:x@127.0.0.1:1/x", app_mode="database")
            monkeypatch.setattr(connection, "settings", unavailable)
            monkeypatch.setattr(api_system, "settings", unavailable)
            assert client.get("/ready").status_code == 503
            preview = replace(app_settings, database_url=None, app_mode="preview")
            monkeypatch.setattr(api_system, "settings", preview)
            assert client.get("/ready").json() == {"status": "preview", "database": "not_used"}
        finally:
            for name in (empty_name, foundation_name, pre005_name, pre006_name, business_name):
                admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


@pytest.mark.parametrize(
    "mutation",
    [
        "DROP FUNCTION fn_sales_change_status(text,text,text)",
        "DROP VIEW vw_inventory_stock",
        "ALTER TABLE dong_don DISABLE TRIGGER trg_inventory_require_recipe",
        "DROP SEQUENCE seq_sales_order_id",
        "UPDATE schema_migrations SET checksum='invalid' WHERE name='004_install_business_objects.sql'",
        "UPDATE schema_migrations SET checksum='invalid' WHERE name='005_nonempty_identifiers.sql'",
        "UPDATE schema_migrations SET checksum='invalid' WHERE name='006_numeric_domain_validation.sql'",
        "UPDATE schema_migrations SET checksum='invalid' WHERE name='007_integrity_and_date_validation.sql'",
        "UPDATE schema_migrations SET checksum='invalid' WHERE name='008_sales_confirmation_integrity.sql'",
        "DELETE FROM schema_migrations WHERE name='005_nonempty_identifiers.sql'",
        "DELETE FROM schema_migrations WHERE name='006_numeric_domain_validation.sql'",
        "DELETE FROM schema_migrations WHERE name='007_integrity_and_date_validation.sql'",
        "DELETE FROM schema_migrations WHERE name='008_sales_confirmation_integrity.sql'",
        "ALTER TABLE nguyen_lieu DROP CONSTRAINT ck_nguyen_lieu_ma_nl_nonempty",
        "ALTER TABLE nguyen_lieu DROP CONSTRAINT ck_nguyen_lieu_ma_nl_nonempty; "
        "ALTER TABLE nguyen_lieu ADD CONSTRAINT ck_nguyen_lieu_ma_nl_nonempty CHECK (true)",
    ],
)
def test_readiness_rejects_incomplete_business_schema(acceptance, mutation):
    client, url = acceptance
    with psycopg.connect(url) as conn:
        conn.execute(mutation)
        conn.commit()
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "BUSINESS_SCHEMA_INCOMPLETE"


def test_readiness_does_not_accept_object_from_another_schema(acceptance):
    client, url = acceptance
    sibling = "sibling_" + uuid4().hex
    with psycopg.connect(url) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(sibling)))
        conn.execute(sql.SQL("CREATE FUNCTION {}.fn_sales_change_status(text,text,text) RETURNS void LANGUAGE sql AS 'SELECT'").format(sql.Identifier(sibling)))
        conn.execute("DROP FUNCTION fn_sales_change_status(text,text,text)")
        conn.commit()
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "BUSINESS_SCHEMA_INCOMPLETE"


def seed_sales_confirmation(url):
    """Tạo đơn nháp cùng phân công hiện hành trong schema thử nghiệm."""

    business_day = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    with psycopg.connect(url) as conn:
        conn.execute(
            """INSERT INTO chi_nhanh
               (ma_cn, ten_cn, dia_chi_cn, sdt_cn, ngay_khai_truong,
                trang_thai_cn, ma_nv_phu_trach)
               VALUES ('CN_HARDEN', 'Chi nhánh', 'Địa chỉ', '0900000001',
                       %s, 'HOAT_DONG', 'NV_HARDEN')""",
            (business_day,),
        )
        conn.execute(
            """INSERT INTO nhan_vien
               (ma_nv, ho_ten, sdt_nv, email_nv, ngay_vao_lam,
                trang_thai_nv, chuc_vu, luong_ca_nhan, ma_cn)
               VALUES ('NV_HARDEN', 'Nhân viên', '0900000002',
                       'harden@example.test', %s, 'DANG_LAM', 'Thu ngân', 0, 'CN_HARDEN')""",
            (business_day,),
        )
        conn.execute(
            "INSERT INTO nhan_vien_quyen VALUES ('NV_HARDEN', 'SELL')"
        )
        conn.execute(
            """INSERT INTO phan_cong
               (ma_nv, so_pc, ngay_lam, gio_bat_dau, gio_ket_thuc, nhiem_vu, ma_cn)
               VALUES ('NV_HARDEN', 1, %s, '00:00', '23:59:59.999999',
                       'Bán hàng', 'CN_HARDEN')""",
            (business_day,),
        )
        conn.execute(
            """INSERT INTO nguyen_lieu VALUES
               ('NL_HARDEN', 'Nguyên liệu', 'g', NULL, 'DANG_DUNG')"""
        )
        conn.execute(
            """INSERT INTO san_pham
               (ma_sp, ten_mon, kich_co, loai_sp, trang_thai_sp, gia_ban)
               VALUES ('SP_MAIN', 'Đồ uống', 'M', 'DO_UONG', 'DANG_BAN', 20.00),
                      ('SP_ALT', 'Đồ uống khác', 'M', 'DO_UONG', 'DANG_BAN', 25.00),
                      ('TP_MAIN', 'Topping', 'M', 'TOPPING', 'DANG_BAN', 4.00)"""
        )
        conn.execute(
            """INSERT INTO cong_thuc VALUES
               ('SP_MAIN', 'NL_HARDEN', 1),
               ('SP_ALT', 'NL_HARDEN', 1),
               ('TP_MAIN', 'NL_HARDEN', 1)"""
        )
        conn.execute(
            """INSERT INTO don_hang
               (ma_don, thoi_diem_tao, so_phuc_vu, kenh_ban, trang_thai_don,
                ma_cn, ma_nv_lap)
               VALUES ('DH_HARDEN', now(), 1, 'TAI_CHO', 'NHAP',
                       'CN_HARDEN', 'NV_HARDEN')"""
        )
        conn.execute(
            """INSERT INTO dong_don
               (ma_don, so_dong, ma_sp, so_luong, don_gia_chot, so_dong_cha)
               VALUES ('DH_HARDEN', 1, 'SP_MAIN', 1, 1.00, NULL),
                      ('DH_HARDEN', 2, 'TP_MAIN', 1, 1.00, 1)"""
        )


def test_confirm_order_snapshots_prices_and_completed_order_survives_stop(acceptance):
    client, url = acceptance
    call, _ = operation_caller(client)
    seed_sales_confirmation(url)
    with psycopg.connect(url) as conn:
        conn.execute(
            "UPDATE san_pham SET gia_ban=30.25 WHERE ma_sp='SP_MAIN'"
        )
        conn.execute(
            "UPDATE san_pham SET gia_ban=5.50 WHERE ma_sp='TP_MAIN'"
        )
    confirmed = call(
        "sales.confirm_order",
        {"order_id": "DH_HARDEN", "employee_id": "NV_HARDEN"},
    )[0]
    assert confirmed["order_status"] == "DA_XAC_NHAN"
    assert confirmed["merchandise_amount"] == "35.75"
    with psycopg.connect(url) as conn:
        assert conn.execute(
            "SELECT so_dong, don_gia_chot FROM dong_don WHERE ma_don='DH_HARDEN' ORDER BY so_dong"
        ).fetchall() == [(1, Decimal("30.25")), (2, Decimal("5.50"))]
        conn.execute(
            "UPDATE san_pham SET trang_thai_sp='NGUNG_BAN' WHERE ma_sp='SP_MAIN'"
        )
    call(
        "sales.pay_order",
        {"order_id": "DH_HARDEN", "payment_method": "TIEN_MAT", "reference": None},
    )
    for status in ("DANG_CHE_BIEN", "HOAN_TAT"):
        assert call(
            "sales.change_status",
            {"order_id": "DH_HARDEN", "status": status, "employee_id": "NV_HARDEN"},
        )[0]["order_status"] == status


@pytest.mark.parametrize("stopped_product", ["SP_MAIN", "TP_MAIN"])
def test_confirm_order_rejects_stopped_main_or_topping(acceptance, stopped_product):
    client, url = acceptance
    call, _ = operation_caller(client)
    seed_sales_confirmation(url)
    with psycopg.connect(url) as conn:
        conn.execute(
            "UPDATE san_pham SET trang_thai_sp='NGUNG_BAN' WHERE ma_sp=%s",
            (stopped_product,),
        )
        order_before = conn.execute(
            "SELECT * FROM don_hang WHERE ma_don='DH_HARDEN'"
        ).fetchone()
        lines_before = conn.execute(
            "SELECT * FROM dong_don WHERE ma_don='DH_HARDEN' ORDER BY so_dong"
        ).fetchall()
    denied = call(
        "sales.confirm_order",
        {"order_id": "DH_HARDEN", "employee_id": "NV_HARDEN"},
        expected=400,
    )
    assert denied["detail"]["code"] == "BUSINESS_RULE_VIOLATION"
    with psycopg.connect(url) as conn:
        assert conn.execute(
            "SELECT * FROM don_hang WHERE ma_don='DH_HARDEN'"
        ).fetchone() == order_before
        assert conn.execute(
            "SELECT * FROM dong_don WHERE ma_don='DH_HARDEN' ORDER BY so_dong"
        ).fetchall() == lines_before

    call("sales.delete_line", {"order_id": "DH_HARDEN", "line_no": 2})
    if stopped_product == "SP_MAIN":
        call("sales.delete_line", {"order_id": "DH_HARDEN", "line_no": 1})
        call(
            "sales.add_line",
            {"order_id": "DH_HARDEN", "product_id": "SP_ALT", "quantity": 1,
             "parent_line": None, "note": None},
        )
    assert call(
        "sales.confirm_order",
        {"order_id": "DH_HARDEN", "employee_id": "NV_HARDEN"},
    )[0]["order_status"] == "DA_XAC_NHAN"


def test_receipt_detail_derives_exact_amounts(acceptance):
    client, url = acceptance
    call, _ = operation_caller(client)
    seed_sales_confirmation(url)
    with psycopg.connect(url) as conn:
        conn.execute(
            """INSERT INTO nha_cung_cap VALUES
               ('NCC_HARDEN', 'Nhà cung cấp', '0900000003', NULL,
                'Địa chỉ', 'HOP_TAC')"""
        )
        conn.execute(
            """INSERT INTO nguyen_lieu VALUES
               ('NL_SECOND', 'Nguyên liệu hai', 'g', NULL, 'DANG_DUNG')"""
        )
        conn.execute(
            """INSERT INTO phieu_nhap
               (so_phieu, thoi_diem_nhap, ghi_chu_nhap, ma_ncc, ma_cn, ma_nv_nhan)
               VALUES ('PN_TOTAL', now(), 'Tổng tiền', 'NCC_HARDEN', 'CN_HARDEN', 'NV_HARDEN'),
                      ('PN_EMPTY', now(), NULL, 'NCC_HARDEN', 'CN_HARDEN', 'NV_HARDEN')"""
        )
        conn.execute(
            """INSERT INTO chi_tiet_nhap VALUES
               ('PN_TOTAL', 'NL_HARDEN', 1.234, 2.50),
               ('PN_TOTAL', 'NL_SECOND', 99999999999.999, 999999999999.99)"""
        )
    detail = call("inventory.receipt_detail", {"receipt_id": "PN_TOTAL"})[0]
    assert detail["receipt_id"] == "PN_TOTAL"
    assert (detail["supplier_id"], detail["branch_id"], detail["employee_id"], detail["note"]) == (
        "NCC_HARDEN", "CN_HARDEN", "NV_HARDEN", "Tổng tiền"
    )
    assert detail["received_at"]
    assert [line["ingredient_id"] for line in detail["lines"]] == ["NL_HARDEN", "NL_SECOND"]
    assert detail["lines"][0]["line_amount"] == "3.08500"
    large_amount = Decimal("99999999999.999") * Decimal("999999999999.99")
    assert large_amount > Decimal("999999999999.99")
    assert detail["lines"][1]["line_amount"] == str(large_amount)
    assert detail["total_amount"] == str(Decimal("3.08500") + large_amount)
    assert detail["lines"][0]["quantity"] == "1.234"
    assert detail["lines"][0]["unit_price"] == "2.50"
    assert detail["lines"][0]["ingredient_name"] == "Nguyên liệu"
    assert detail["lines"][0]["unit"] == "g"
    empty = call("inventory.receipt_detail", {"receipt_id": "PN_EMPTY"})[0]
    assert empty["lines"] == [] and empty["total_amount"] == "0"
    assert call("inventory.receipt_detail", {"receipt_id": "PN_UNKNOWN"}) == []


def test_confirm_order_holds_product_lock_until_commit(acceptance):
    _, url = acceptance
    seed_sales_confirmation(url)
    ready = Event()
    worker_pid = {}

    def stop_product():
        with psycopg.connect(url) as updating:
            updating.execute("SET lock_timeout = '5s'")
            worker_pid["value"] = updating.execute(
                "SELECT pg_backend_pid()"
            ).fetchone()[0]
            ready.set()
            updating.execute(
                "SELECT * FROM fn_inventory_save_product(%s)",
                (Jsonb({"product_id": "SP_MAIN", "status": "NGUNG_BAN"}),),
            )

    with psycopg.connect(url) as confirming:
        confirmed = confirming.execute(
            "SELECT order_status FROM fn_sales_confirm_order('DH_HARDEN','NV_HARDEN')"
        ).fetchone()
        assert confirmed == ("DA_XAC_NHAN",)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(stop_product)
            assert ready.wait(timeout=2)
            observed_lock = False
            try:
                deadline = monotonic() + 2
                while monotonic() < deadline:
                    wait_type = confirming.execute(
                        "SELECT wait_event_type FROM pg_stat_activity WHERE pid=%s",
                        (worker_pid["value"],),
                    ).fetchone()[0]
                    if wait_type == "Lock":
                        observed_lock = True
                        break
                    if future.done():
                        break
            finally:
                confirming.commit()
            future.result(timeout=5)
        assert observed_lock, "Inventory phải chờ khóa sản phẩm đến khi xác nhận commit"

    with psycopg.connect(url) as conn:
        assert conn.execute(
            "SELECT trang_thai_don FROM don_hang WHERE ma_don='DH_HARDEN'"
        ).fetchone() == ("DA_XAC_NHAN",)
        assert conn.execute(
            "SELECT trang_thai_sp FROM san_pham WHERE ma_sp='SP_MAIN'"
        ).fetchone() == ("NGUNG_BAN",)


def test_confirm_order_rechecks_product_after_inventory_commit(acceptance):
    _, url = acceptance
    seed_sales_confirmation(url)
    ready = Event()
    worker_pid = {}

    def confirm_order():
        with psycopg.connect(url) as confirming:
            confirming.execute("SET lock_timeout = '5s'")
            worker_pid["value"] = confirming.execute(
                "SELECT pg_backend_pid()"
            ).fetchone()[0]
            ready.set()
            confirming.execute(
                "SELECT * FROM fn_sales_confirm_order('DH_HARDEN','NV_HARDEN')"
            )

    with psycopg.connect(url) as updating:
        updating.execute(
            "UPDATE san_pham SET trang_thai_sp='NGUNG_BAN' WHERE ma_sp='TP_MAIN'"
        )
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(confirm_order)
            assert ready.wait(timeout=2)
            observed_lock = False
            try:
                deadline = monotonic() + 2
                while monotonic() < deadline:
                    wait_type = updating.execute(
                        "SELECT wait_event_type FROM pg_stat_activity WHERE pid=%s",
                        (worker_pid["value"],),
                    ).fetchone()[0]
                    if wait_type == "Lock":
                        observed_lock = True
                        break
                    if future.done():
                        break
            finally:
                updating.commit()
            with pytest.raises(psycopg.errors.RaiseException, match="đã ngừng bán"):
                future.result(timeout=5)
        assert observed_lock, "Sales phải chờ Inventory hoàn tất đổi trạng thái"

    with psycopg.connect(url) as conn:
        assert conn.execute(
            "SELECT trang_thai_don FROM don_hang WHERE ma_don='DH_HARDEN'"
        ).fetchone() == ("NHAP",)
        assert conn.execute(
            "SELECT so_dong, don_gia_chot FROM dong_don WHERE ma_don='DH_HARDEN' ORDER BY so_dong"
        ).fetchall() == [(1, Decimal("1.00")), (2, Decimal("1.00"))]
