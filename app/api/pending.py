from fastapi import APIRouter, HTTPException
from app.db.registry import get_operation

router = APIRouter(tags=["sql integration"])

def pending(operation_id: str):
    operation = get_operation(operation_id)
    if not operation:
        raise HTTPException(404, "Unknown operation")
    raise HTTPException(501, {"code": "SQL_NOT_IMPLEMENTED", "message": "Nghiệp vụ SQL đang chờ thành viên triển khai.", "operation": operation_id})

@router.get("/api/orders")
def orders(): return pending("sales.list_orders")
@router.get("/api/orders/{order_id}")
def order_detail(order_id: str): return pending("sales.order_detail")
@router.post("/api/orders")
def create_order(): return pending("sales.create_order")
@router.get("/api/inventory")
def inventory(): return pending("inventory.list_stock")
@router.get("/api/products")
def products(): return pending("inventory.list_products")
@router.get("/api/branches")
def branches(): return pending("hr.list_branches")
@router.get("/api/employees")
def employees(): return pending("hr.list_employees")
@router.get("/api/analytics/dashboard")
def dashboard(): return pending("analytics.dashboard")
