from fastapi.testclient import TestClient
from app.main import app

def test_pending_operation_is_honest():
    response = TestClient(app).get("/api/orders")
    assert response.status_code == 501
    assert response.json()["detail"]["code"] == "SQL_NOT_IMPLEMENTED"

def test_unknown_page_is_404():
    assert TestClient(app).get("/not-a-page").status_code == 404
