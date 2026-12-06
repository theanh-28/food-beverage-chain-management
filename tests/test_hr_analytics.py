"""Kiểm quyền, transaction chi nhánh, cây quản lý, phân ca và báo cáo HR."""

"""Kiểm tra SQL trong schema riêng, kể cả khi Registry còn chờ leader duyệt."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from time import monotonic, sleep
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


def test_inventory_receiving_permission_at_assigned_branch_and_shift(db):
    branch(db)
    branch(db, "CN2", "NV2")
    run(db, "hr.save_employee", employee=employee("NV3"))
    run(db, "hr.save_assignment", assignment=dict(
        employee_id="NV3", branch_id="CN1", work_date="2026-03-01",
        start_time="08:00", end_time="10:00", task="Nhập hàng"))

    # Kiểm tra mã PR #8 đang truyền vào hàm HR dùng chung.
    def decision(branch_id, occurred_at):
        return db.execute(
            "SELECT allowed, reason_code FROM fn_check_employee_permission(%s, %s, %s, %s)",
            ("NV3", "NHAP_HANG", branch_id, occurred_at),
        ).fetchone()

    during_shift = "2026-03-01 09:00+07"
    run(db, "hr.save_permissions", employee_id="NV3", permissions=[{"permission": "SELL"}])
    assert decision("CN1", during_shift) == {"allowed": False, "reason_code": "PERMISSION_DENIED"}

    run(db, "hr.save_permissions", employee_id="NV3",
        permissions=[{"permission": "SELL"}, {"permission": "NHAP_HANG"}])
    assert decision("CN1", during_shift) == {"allowed": True, "reason_code": None}
    assert decision("CN2", during_shift) == {"allowed": False, "reason_code": "NO_ACTIVE_ASSIGNMENT"}
    assert decision("CN1", "2026-03-01 10:00+07") == {
        "allowed": False, "reason_code": "NO_ACTIVE_ASSIGNMENT",
    }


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


@pytest.fixture
def hr_client(hr_database, monkeypatch):
    test_settings = replace(settings, database_url=hr_database, app_mode="database")
    monkeypatch.setattr(connection, "settings", test_settings)
    monkeypatch.setattr(operations, "settings", test_settings)

    # Leader sẽ bật Registry khi đã duyệt và cài migration.
    def reviewed_operation(operation_id):
        op = get_operation(operation_id)
        return replace(op, status="IMPLEMENTED")

    monkeypatch.setattr(operations, "get_operation", reviewed_operation)
    return TestClient(app)


def test_branch_creation_commits_as_one_api_operation(hr_client):
    client = hr_client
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


def test_invalid_hr_payload_preserves_saved_data(hr_client, hr_database):
    with psycopg.connect(hr_database, row_factory=dict_row) as conn:
        branch(conn)
        run(conn, "hr.save_assignment", assignment=dict(
            employee_id="NV1", branch_id="CN1", work_date="2026-03-01",
            start_time="08:00", end_time="10:00", task="Bán hàng"))
        run(conn, "hr.save_permissions", employee_id="NV1", permissions=[{"permission": "SELL"}])

    invalid_payloads = [
        ("hr.save_employee", {"employee": {"employee_id": "NV1", "start_date": "tomorrow"}}),
        ("hr.save_employee", {"employee": {"employee_id": "NV1", "start_date": "2026-02-30"}}),
        ("hr.save_employee", {"employee": {"employee_id": "NV1", "phone": "0" * 30}}),
        ("hr.save_branch", {"branch": {"branch_id": "CN1", "opened_on": "2026-2-1"}}),
        ("hr.save_assignment", {"assignment": {"employee_id": "NV1", "assignment_no": 1, "end_time": "24:00"}}),
        ("hr.save_assignment", {"assignment": {"employee_id": "NV1", "assignment_no": 1, "start_time": "08:70"}}),
        ("hr.save_assignment", {"assignment": {"employee_id": "NV1", "assignment_no": 2**32}}),
    ]
    for permission in ("x" * 41, " SELL", "SELL\t"):
        invalid_payloads.append(("hr.save_permissions", {
            "employee_id": "NV1", "permissions": [{"permission": permission}]}))
    for operation, params in invalid_payloads:
        response = hr_client.post(f"/api/operations/{operation}", json={"params": params})
        assert response.status_code == 400, response.text

    with psycopg.connect(hr_database) as conn:
        assert conn.execute("SELECT ngay_vao_lam::text, sdt_nv FROM nhan_vien").fetchone() == ("2026-01-01", "0123")
        assert conn.execute("SELECT ngay_khai_truong::text FROM chi_nhanh").fetchone() == ("2026-01-01",)
        assert conn.execute("SELECT gio_bat_dau::text, gio_ket_thuc::text FROM phan_cong").fetchone() == (
            "08:00:00", "10:00:00")
        assert conn.execute("SELECT quyen_thao_tac FROM nhan_vien_quyen").fetchone() == ("SELL",)
        assert conn.execute(
            "SELECT reason_code FROM fn_check_employee_permission('NV1','sell','CN1','2026-03-01 09:00+07')"
        ).fetchone() == ("PERMISSION_DENIED",)


@pytest.mark.parametrize("second_start, expected_numbers", [("09:00", [1]), ("10:00", [1, 2])])
def test_concurrent_assignments(hr_database, second_start, expected_numbers):
    """Connection đầu giữ khóa NV1; connection sau chờ rồi được cấp số hoặc bị từ chối chồng ca."""

    with psycopg.connect(hr_database, row_factory=dict_row) as seed:
        branch(seed)
        branch(seed, "CN2", "NV2")

    shift = dict(employee_id="NV1", work_date="2026-03-01", branch_id="CN1",
                 start_time="08:00", end_time="10:00", task="Bán hàng")

    def save_second(conn):
        with conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            conn.execute("SET LOCAL statement_timeout = '10s'")
            return run(conn, "hr.save_assignment",
                       assignment=dict(shift, branch_id="CN2", start_time=second_start, end_time="12:00"))[0]

    # Executor nằm ngoài hai connection để thoát lỗi vẫn giải phóng khóa trước khi đợi thread.
    with (
        psycopg.connect(hr_database, row_factory=dict_row) as second,
        ThreadPoolExecutor(max_workers=1) as executor,
        psycopg.connect(hr_database, row_factory=dict_row) as first,
    ):
        second_pid = second.info.backend_pid
        with first.transaction():
            first.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            assert run(first, "hr.save_assignment", assignment=shift)[0]["assignment_no"] == 1
            future = executor.submit(save_second, second)
            deadline = monotonic() + 5
            while first.info.backend_pid not in first.execute(
                "SELECT pg_blocking_pids(%s) AS pids", (second_pid,)
            ).fetchone()["pids"]:
                assert not future.done(), "Ca thứ hai kết thúc trước khi lấy khóa nhân viên"
                assert monotonic() < deadline, "Ca thứ hai không chờ khóa nhân viên"
                sleep(0.01)

        if len(expected_numbers) == 1:
            with pytest.raises(psycopg.errors.RaiseException, match="ca chồng giờ"):
                future.result(timeout=10)
        else:
            assert future.result(timeout=10)["assignment_no"] == 2

        saved = run(first, "hr.list_assignments", employee_id="NV1")
        assert [row["assignment_no"] for row in saved] == expected_numbers


@pytest.mark.parametrize(("date_from", "date_to", "amounts", "orders", "low"), [
    ("2026-03-02", None, (14, 8, 6), 1, 0),
    (None, "2026-03-02", (12, 9, 3), 2, 1),
    (None, None, (16, 10, 6), 2, 0),
])
def test_analytics_optional_dates(db, date_from, date_to, amounts, orders, low):
    branch(db)
    branch(db, "CN2", "NV2")
    db.execute((MODULE / "tests/report_fixture.sql").read_text())
    filters = dict(branch_id="CN1", date_from=date_from, date_to=date_to)
    flow = run(db, "analytics.inventory_flow", **filters)[0]
    assert (flow["received"], flow["consumed"], flow["remaining"]) == amounts
    dashboard = run(db, "analytics.dashboard", **filters)[0]
    assert dashboard["order_count"] == orders
    assert dashboard["revenue"] == 75 * orders
    assert dashboard["low_stock_count"] == low
    # CN2 có một đơn đã thanh toán đang chế biến, vẫn đưa vào doanh thu.
    total = run(db, "analytics.dashboard")[0]
    assert (total["order_count"], total["revenue"]) == (3, 225)


@pytest.mark.parametrize(("branch_id", "threshold", "remaining", "expected_count"), [
    ("CN3", None, -3, 1),
    ("CN3", 0, -3, 1),
    ("CN2", 4, 4, 0),
    ("CN2", None, 4, 0),
    ("CN2", 5, 4, 1),
])
def test_dashboard_low_stock_threshold(db, branch_id, threshold, remaining, expected_count):
    branch(db)
    branch(db, "CN2", "NV2")
    branch(db, "CN3", "NV3")
    db.execute((MODULE / "tests/report_fixture.sql").read_text())
    if threshold is not None:
        db.execute("INSERT INTO ton VALUES (%s, 'NL1', %s)", (branch_id, threshold))

    filters = dict(branch_id=branch_id, date_to="2026-03-02")
    flow = run(db, "analytics.inventory_flow", **filters)
    assert [row["remaining"] for row in flow] == [remaining]
    assert run(db, "analytics.dashboard", **filters)[0]["low_stock_count"] == expected_count

    stored = db.execute("SELECT nguong_toi_thieu FROM ton WHERE ma_cn = %s", (branch_id,)).fetchall()
    assert [row["nguong_toi_thieu"] for row in stored] == ([] if threshold is None else [threshold])
