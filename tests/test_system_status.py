"""Kiểm metadata Registry được công bố đầy đủ và JSON safe."""

from fastapi.testclient import TestClient

from app.main import app


def test_status_metadata_is_json_safe_and_complete():
    response = TestClient(app).get("/api/system/status")
    assert response.status_code == 200
    payload = response.json()
    business = [item for item in payload["operations"] if item["module"] != "system"]
    assert len(business) == 38
    assert {item["status"] for item in business} == {"IMPLEMENTED"}
    create_draft = next(item for item in business if item["id"] == "sales.create_draft")
    branch_id = next(item for item in create_draft["params"] if item["name"] == "branch_id")
    assert branch_id == {"name": "branch_id", "type": "string", "required": True, "nullable": False, "has_default": False, "default": None}
    list_orders = next(item for item in business if item["id"] == "sales.list_orders")
    optional = next(item for item in list_orders["params"] if item["name"] == "branch_id")
    assert optional["required"] is False
    assert optional["nullable"] is True
    assert optional["has_default"] is True
    assert optional["default"] is None
