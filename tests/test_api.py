from fastapi.testclient import TestClient
from app.main import app

def test_pending_operation_is_honest():
    response = TestClient(app).post("/api/operations/sales.list_orders", json={"params": {}})
    assert response.status_code == 501
    assert response.json()["detail"]["code"] == "SQL_NOT_IMPLEMENTED"

def test_unknown_page_is_404():
    assert TestClient(app).get("/not-a-page").status_code == 404
