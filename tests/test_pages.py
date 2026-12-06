"""Kiểm các route trang MVP được FastAPI phục vụ."""

from fastapi.testclient import TestClient
from app.main import app

def test_mvp_pages_load():
    client = TestClient(app)
    for page in ["/", "/sales", "/orders", "/inventory", "/products", "/employees", "/analytics", "/sql-status"]:
        assert client.get(page).status_code == 200
