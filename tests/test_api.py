"""Kiểm API từ chối operation chưa triển khai, route lạ và lỗi quyền SQL."""

from fastapi.testclient import TestClient

from app.db import registry
from app.db.registry import Operation, ParamSpec
from app.main import app


def test_pending_operation_is_honest(monkeypatch):
    operation = Operation(
        "test.pending",
        "test",
        "test",
        "tests/fixtures/sql/echo.sql",
        "/",
        "POST",
        status="PENDING",
        params=(ParamSpec("message", "string", True),),
    )
    monkeypatch.setattr(registry, "OPERATIONS", registry.OPERATIONS + (operation,))
    response = TestClient(app).post(
        "/api/operations/test.pending", json={"params": {"message": "không chạy"}}
    )
    assert response.status_code == 501
    assert response.json()["detail"]["code"] == "SQL_NOT_IMPLEMENTED"

def test_unknown_page_is_404():
    assert TestClient(app).get("/not-a-page").status_code == 404

def test_sales_permission_denial_maps_to_business_http_error(monkeypatch):
    import psycopg.errors
    from app.api import operations as api_operations

    operation = Operation(
        "sales.permission_test",
        "sales",
        "test",
        "tests/fixtures/sql/echo.sql",
        "/",
        "POST",
        status="IMPLEMENTED",
    )
    monkeypatch.setattr(api_operations, "get_operation", lambda _: operation)

    def deny_permission(*args, **kwargs):
        raise psycopg.errors.RaiseException("permission denied")

    monkeypatch.setattr(api_operations.SqlExecutor, "execute_operation", deny_permission)
    response = TestClient(app).post(
        "/api/operations/sales.permission_test", json={"params": {}}
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "BUSINESS_RULE_VIOLATION"
