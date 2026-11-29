"""Kiểm tra SQL trong schema riêng, kể cả khi Registry còn chờ leader duyệt."""
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.api import operations
from app.config import settings
from app.db import connection
from app.db.registry import get_operation
from app.main import app

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "database/modules/hr_analytics"


@pytest.fixture
def hr_database(database_url):
    schema_name = "hr_test_" + uuid4().hex
    schema = sql.Identifier(schema_name)
    url = make_conninfo(database_url, options=f"-c search_path={schema_name}")
    with psycopg.connect(database_url) as admin:
        with admin.transaction():
            admin.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
            admin.execute(sql.SQL("SET LOCAL search_path TO {}").format(schema))
            for path in sorted((ROOT / "database/migrations").glob("00[1-3]_*.sql")):
                admin.execute(path.read_text(encoding="utf-8"))
            admin.execute((MODULE / "hr_objects.sql").read_text(encoding="utf-8"))
        try:
            yield url
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


@pytest.fixture
def db(hr_database):
    with psycopg.connect(hr_database, row_factory=dict_row) as conn:
        yield conn
        conn.rollback()


def run(db, name, **values):
    op = get_operation(name)
    params = {p.name: values.get(p.name) for p in op.params}
    for key, value in params.items():
        if isinstance(value, (list, dict)):
            params[key] = Jsonb(value)
    return db.execute((ROOT / op.path).read_text(), params).fetchall()


def employee(key, branch="CN1", manager=None):
    return dict(employee_id=key, branch_id=branch, manager_id=manager, name=key,
                phone="0123", email=f"{key.lower()}@example.test", start_date="2026-01-01",
                status="DANG_LAM", role="NV", salary=100)


def branch(db, key="CN1", manager="NV1"):
    payload = dict(branch_id=key, manager=employee(manager, key), name=key,
                   phone="0123", address="HN", opened_on="2026-01-01", status="HOAT_DONG")
    return run(db, "hr.save_branch", branch=payload)[0]


def test_manager_and_partial_updates(db):
    assert branch(db)["manager_id"] == "NV1"
    branch(db, "CN2", "NV2")
    db.execute("SET CONSTRAINTS ALL IMMEDIATE")
    db.execute("SET CONSTRAINTS ALL DEFERRED")
    for patch in [dict(branch_id="CN2"), dict(status="NGUNG_LAM"), dict(name=None),
                  dict(manager_id="NV1"), dict(other="x")]:
        with pytest.raises(psycopg.Error), db.transaction():
            run(db, "hr.save_employee", employee=dict(employee_id="NV1", **patch))

    with pytest.raises(psycopg.errors.ForeignKeyViolation), db.transaction():
        run(db, "hr.save_employee", employee=employee("BAD", "MISSING"))
        db.execute("SET CONSTRAINTS ALL IMMEDIATE")
    with pytest.raises(psycopg.errors.RaiseException), db.transaction():
        run(db, "hr.save_branch", branch={"branch_id": "CN1", "manager": {"employee_id": "NV2"}})

    run(db, "hr.save_employee", employee=employee("NV3", manager="NV1"))
    with pytest.raises(psycopg.errors.RaiseException), db.transaction():
        run(db, "hr.save_employee", employee=dict(employee_id="NV1", manager_id="NV3"))
    assert run(db, "hr.management_tree", employee_id="NV1")[-1]["path"] == ["NV1", "NV3"]
    assert run(db, "hr.employee_detail", employee_id="NV3")[0]["manager_name"] == "NV1"
    changed = run(db, "hr.save_employee", employee=dict(employee_id="NV3", manager_id=None))[0]
    assert changed["name"] == "NV3" and changed["manager_id"] is None
    assert run(db, "hr.save_branch", branch={"branch_id": "CN1", "manager": {"employee_id": "NV3"}})[0]["manager_id"] == "NV3"
    assert len(run(db, "hr.list_branches", status="HOAT_DONG")) == 2
    assert len(run(db, "hr.list_employees", branch_id="CN1")) == 2


def test_assignment_and_permission(db):
    branch(db)
    branch(db, "CN2", "NV2")
    run(db, "hr.save_employee", employee=employee("NV3"))
    def decision(emp="NV3", branch="CN1", at="2026-03-01 08:00+07"):
        return db.execute("SELECT * FROM fn_check_employee_permission(%s, 'SELL', %s, %s)",
                          (emp, branch, at)).fetchone()
    assert decision("missing")["reason_code"] == "EMPLOYEE_NOT_FOUND"
    assert decision(branch="missing")["reason_code"] == "BRANCH_NOT_FOUND"
    assert decision()["reason_code"] == "PERMISSION_DENIED"
    run(db, "hr.save_permissions", employee_id="NV3", permissions=[{"permission": "SELL"}])
    assert run(db, "hr.list_permissions", employee_id="NV3")[0]["permission"] == "SELL"
    assert decision()["reason_code"] == "NO_ACTIVE_ASSIGNMENT"
    shift = dict(employee_id="NV3", work_date="2026-03-01", branch_id="CN1",
                 start_time="08:00", end_time="10:00", task="Bán hàng")
    assert run(db, "hr.save_assignment", assignment=shift)[0]["assignment_no"] == 1
    assert decision(at="2026-03-01 01:00+00") == {"allowed": True, "reason_code": None}
    assert decision(at="2026-03-01 10:00+07")["allowed"] is False
    assert decision(branch="CN2")["allowed"] is False
    for start, end in [("07:00", "09:00"), ("07:00", "11:00"), ("11:00", "10:00")]:
        with pytest.raises(psycopg.Error), db.transaction():
            run(db, "hr.save_assignment", assignment=dict(shift, start_time=start, end_time=end, branch_id="CN2"))
    run(db, "hr.save_assignment", assignment=dict(shift, start_time="10:00", end_time="12:00"))
    run(db, "hr.save_assignment", assignment=dict(employee_id="NV3", assignment_no=2, task="Kho"))
    assert run(db, "hr.list_assignments", work_date="2026-03-01")[-1]["task"] == "Kho"
    assert run(db, "hr.save_permissions", employee_id="NV3", permissions=[])[0]["permission_count"] == 0
    run(db, "hr.save_branch", branch=dict(branch_id="CN1", status="NGUNG_HOAT_DONG"))
    assert decision()["reason_code"] == "BRANCH_INACTIVE"
    run(db, "hr.save_employee", employee=dict(employee_id="NV3", status="NGUNG_LAM"))
    assert decision()["reason_code"] == "EMPLOYEE_INACTIVE"


def test_analytics_reads_module_contracts(db):
    branch(db)
    branch(db, "CN2", "NV2")
    db.execute((MODULE / "tests/report_fixture.sql").read_text())
    filters = dict(date_from="2026-03-02", date_to="2026-03-02", branch_id="CN1")
    assert run(db, "analytics.revenue", group_by="day", **filters)[0]["revenue"] == 75
    assert run(db, "analytics.revenue", group_by="branch", **filters)[0]["branch_id"] == "CN1"
    assert run(db, "analytics.revenue", group_by="sales_channel", **filters)[0]["sales_channel"] == "TAI_CHO"
    with pytest.raises(psycopg.errors.RaiseException), db.transaction():
        run(db, "analytics.revenue", group_by="unknown", **filters)
    with pytest.raises(psycopg.errors.RaiseException), db.transaction():
        run(db, "analytics.revenue", group_by="unknown", **dict(filters, branch_id="unknown"))
    products = run(db, "analytics.top_products", **filters)
    assert [(p["product_id"], p["quantity_sold"], p["merchandise_amount"], p["rank"]) for p in products] == [
        ("SP1", 2, 80, 1), ("SP2", 1, 10, 2)]
    assert run(db, "analytics.dashboard", **filters) == [
        dict(revenue=75, order_count=1, low_stock_count=1, top_product_id="SP1", top_product_name="Trà")]
    flow = run(db, "analytics.inventory_flow", **filters)[0]
    assert (flow["received"], flow["consumed"], flow["remaining"]) == (10, 7, 3)
    flow = run(db, "analytics.inventory_flow", **dict(filters, branch_id=None))[0]
    assert (flow["received"], flow["consumed"], flow["remaining"]) == (15, 8, 7)
    assert run(db, "analytics.dashboard", branch_id="unknown")[0]["top_product_id"] is None


def test_branch_creation_commits_as_one_api_operation(hr_database, monkeypatch):
    test_settings = replace(settings, database_url=hr_database, app_mode="database")
    monkeypatch.setattr(connection, "settings", test_settings)
    monkeypatch.setattr(operations, "settings", test_settings)

    # Leader sẽ bật Registry khi đã duyệt và cài migration.
    def reviewed_operation(operation_id):
        op = get_operation(operation_id)
        return replace(op, status="IMPLEMENTED")

    monkeypatch.setattr(operations, "get_operation", reviewed_operation)
    client = TestClient(app)
    payload = dict(branch_id="CN1", manager=employee("NV1"), name="Chi nhánh 1",
                   phone="0123", address="HN", opened_on="2026-01-01", status="HOAT_DONG")
    bad_manager = dict(employee("NV1"), manager_id="MISSING")
    rejected = client.post("/api/operations/hr.save_branch",
                           json={"params": {"branch": dict(payload, manager=bad_manager)}})
    assert rejected.status_code == 409

    created = client.post("/api/operations/hr.save_branch", json={"params": {"branch": payload}})
    assert created.status_code == 200
    assert created.json()["rows"][0]["manager_id"] == "NV1"
    employees = client.post("/api/operations/hr.list_employees", json={"params": {"branch_id": "CN1"}})
    assert [row["employee_id"] for row in employees.json()["rows"]] == ["NV1"]
