"""Kiểm template chứa control cần thiết cho các trang quản lý MVP."""

from fastapi.testclient import TestClient

from app.main import app


def test_management_pages_have_specialized_controls():
    client = TestClient(app)
    employees = client.get("/employees")
    products = client.get("/products")
    assert employees.status_code == products.status_code == 200
    for control in ("branch-list", "employee-list", "tree-list", "assignment-list", "management-form"):
        assert f'id="{control}"' in employees.text
    for control in ("product-list", "ingredient-list", "recipe-list", "recipe-product"):
        assert f'id="{control}"' in products.text
    assert '/static/js/management.js' in employees.text
    assert '/static/js/api.js' in products.text


def test_existing_routes_and_sql_registry_remain_visible():
    client = TestClient(app)
    for route in ("/", "/sales", "/orders", "/inventory", "/analytics", "/sql-status"):
        response = client.get(route)
        assert response.status_code == 200
        assert 'id="connection-status"' in response.text
    sql_status = client.get("/sql-status").text
    assert 'id="operation-picker"' in sql_status
    assert 'sales.create_draft' in sql_status
    assert 'analytics.inventory_flow' in sql_status


def test_remaining_workflow_pages_have_business_controls():
    client = TestClient(app)
    for route, controls in {
        "/inventory": ("supplier-list", "receipt-list", "stock-list", "low-list"),
        "/sales": ("draft-form", "order-list", "order-panel"),
        "/orders": ("order-list", "order-panel", "order-status"),
        "/": ("dashboard-metrics", "analytics-branch"),
        "/analytics": ("dashboard-metrics", "revenue-list", "top-list", "flow-list"),
    }.items():
        response = client.get(route)
        assert response.status_code == 200
        assert '/static/js/workflow.js' in response.text
        for control in controls:
            assert f'id="{control}"' in response.text
