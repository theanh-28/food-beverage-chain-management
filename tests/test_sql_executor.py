from fastapi.testclient import TestClient

from app.db.executor import SqlConfigurationError, SqlExecutor
from app.db import registry
from app.db.registry import MISSING, Operation, ParamSpec, get_operation, register_operation
from app.main import app


def test_executor_rejects_paths_outside_repository():
    operation = Operation("bad", "system", "test", "../../outside.sql", "/", "GET", status="IMPLEMENTED")
    try:
        SqlExecutor().execute_operation(operation)
    except SqlConfigurationError:
        pass
    else:
        raise AssertionError("đã chấp nhận đường dẫn ngoài repository")


def test_pending_operation_returns_501():
    response = TestClient(app).post("/api/operations/sales.list_orders", json={"params": {}})
    assert response.status_code == 501
    assert response.json()["detail"]["code"] == "SQL_NOT_IMPLEMENTED"


def test_unknown_operation_returns_404():
    response = TestClient(app).post("/api/operations/unknown.operation", json={"params": {}})
    assert response.status_code == 404


def registered_fixture(operation: Operation, monkeypatch):
    """Chỉ đăng ký fixture trong process test; registry runtime không chứa operation kiểm thử."""
    monkeypatch.setattr(registry, "OPERATIONS", registry.OPERATIONS + (operation,))


def test_implemented_operation_runs_through_api(database_url, monkeypatch):
    operation = Operation("test.echo", "test", "test", "tests/fixtures/sql/echo.sql", "/", "POST", status="IMPLEMENTED", params=(registry.ParamSpec("message", "string", True),))
    registered_fixture(operation, monkeypatch)
    response = TestClient(app).post("/api/operations/test.echo", json={"params": {"message": "O'Reilly"}})
    assert response.status_code == 200
    assert response.json()["rows"] == [{"message": "O'Reilly"}]


def test_sql_with_block_comment_runs_through_api(database_url, monkeypatch):
    operation = Operation("test.block_comment", "test", "test", "tests/fixtures/sql/block_comment_echo.sql", "/", "POST", status="IMPLEMENTED", params=(registry.ParamSpec("message", "string", True),))
    registered_fixture(operation, monkeypatch)
    response = TestClient(app).post("/api/operations/test.block_comment", json={"params": {"message": "ok"}})
    assert response.status_code == 200
    assert response.json()["rows"] == [{"message": "ok"}]


def test_comments_only_file_is_not_executable(database_url):
    operation = Operation("comments", "system", "test", "tests/fixtures/sql/comments_only.sql", "/", "POST", status="IMPLEMENTED")
    try:
        SqlExecutor().execute_operation(operation)
    except SqlConfigurationError:
        pass
    else:
        raise AssertionError("file chỉ có comment đã được chạy")


def test_get_rejects_write_operation():
    response = TestClient(app).get("/api/operations/sales.create_draft")
    assert response.status_code == 405


def test_decimal_date_and_jsonb_adaptation(database_url, monkeypatch):
    operation = Operation("test.typed_params", "test", "test", "tests/fixtures/sql/typed_params.sql", "/", "POST", status="IMPLEMENTED", params=(registry.ParamSpec("amount", "decimal", True), registry.ParamSpec("day", "date", True), registry.ParamSpec("payload", "json", True)))
    registered_fixture(operation, monkeypatch)
    response = TestClient(app).post("/api/operations/test.typed_params", json={"params": {"amount": "12.50", "day": "2026-11-28", "payload": {"code": "000123"}}})
    assert response.status_code == 200
    assert response.json()["rows"][0]["payload"]["code"] == "000123"


def test_invalid_typed_parameter_is_rejected(database_url, monkeypatch):
    operation = Operation("test.invalid_types", "test", "test", "tests/fixtures/sql/typed_params.sql", "/", "POST", status="IMPLEMENTED", params=(registry.ParamSpec("amount", "decimal", True), registry.ParamSpec("day", "date", True), registry.ParamSpec("payload", "json", True)))
    registered_fixture(operation, monkeypatch)
    response = TestClient(app).post("/api/operations/test.invalid_types", json={"params": {"amount": "bad", "day": "2026-11-28", "payload": {}}})
    assert response.status_code == 422


def test_non_finite_decimal_is_rejected(database_url, monkeypatch):
    operation = Operation("test.finite_decimal", "test", "test", "tests/fixtures/sql/typed_params.sql", "/", "POST", status="IMPLEMENTED", params=(registry.ParamSpec("amount", "decimal", True), registry.ParamSpec("day", "date", True), registry.ParamSpec("payload", "json", True)))
    registered_fixture(operation, monkeypatch)
    response = TestClient(app).post("/api/operations/test.finite_decimal", json={"params": {"amount": "NaN", "day": "2026-11-28", "payload": {}}})
    assert response.status_code == 422


def test_optional_contract_parameters_default_to_null():
    operation = get_operation("sales.list_orders")
    assert operation is not None
    assert all(spec.nullable and spec.default is None for spec in operation.params)


def test_explicit_optional_default_is_not_replaced_by_null(monkeypatch):
    monkeypatch.setitem(
        registry.PARAMS,
        "test.explicit_default",
        (ParamSpec("limit", "integer", default=50),),
    )
    operation = register_operation(
        "test.explicit_default",
        "test",
        "test",
        "tests/fixtures/sql/echo.sql",
        "Giữ default tường minh để SQL nhận đủ placeholder.",
    )
    assert operation.params[0].default == 50
    assert operation.params[0].default is not MISSING
