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
