from fastapi.testclient import TestClient

from app.db.executor import SqlConfigurationError, SqlExecutor
from app.db.registry import Operation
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


def test_implemented_operation_runs_through_api(database_url):
    response = TestClient(app).post("/api/operations/system.echo", json={"params": {"message": "O'Reilly"}})
    assert response.status_code == 200
    assert response.json()["rows"] == [{"message": "O'Reilly"}]
