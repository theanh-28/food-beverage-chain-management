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


def test_sales_ddl_compiles_on_postgresql(database_url):
    import psycopg

    objects = (SALES / "sales_objects.sql").read_text(encoding="utf-8")
    with psycopg.connect(database_url) as conn:
        try:
            with conn.cursor() as cur:
                # HR owns the real implementation. This transaction-local stub lets CI
                # compile Sales DDL before the HR migration is merged.
                cur.execute(
                    """
                    CREATE OR REPLACE FUNCTION fn_check_employee_permission(
                        employee_id text, permission text, branch_id text, occurred_at timestamptz
                    ) RETURNS TABLE(allowed boolean, reason_code text)
                    LANGUAGE sql AS $fn$ SELECT true, NULL::text $fn$;
                    """
                )
                cur.execute(objects)
        finally:
            # Keep the shared CI database clean; PostgreSQL rolls back DDL as well.
            conn.rollback()
