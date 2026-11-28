from dataclasses import asdict, dataclass

@dataclass(frozen=True)
class Operation:
    id: str
    module: str
    owner: str
    path: str
    api: str
    status: str = "PENDING"

OPERATIONS = (
    Operation("system.table_counts", "system", "Foundation", "database/technical/table_counts.sql", "/api/system/schema", "IMPLEMENTED"),
    Operation("sales.list_orders", "sales", "Hoàng Hoài Nam", "database/modules/sales/queries/list_orders.sql", "/api/orders"),
    Operation("sales.order_detail", "sales", "Hoàng Hoài Nam", "database/modules/sales/queries/order_detail.sql", "/api/orders/{order_id}"),
    Operation("sales.create_order", "sales", "Hoàng Hoài Nam", "database/modules/sales/procedures/create_order.sql", "/api/orders"),
    Operation("inventory.list_stock", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/queries/list_stock.sql", "/api/inventory"),
    Operation("inventory.list_products", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/queries/list_products.sql", "/api/products"),
    Operation("inventory.create_receipt", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/procedures/create_receipt.sql", "/api/receipts"),
    Operation("hr.list_branches", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/list_branches.sql", "/api/branches"),
    Operation("hr.list_employees", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/list_employees.sql", "/api/employees"),
    Operation("analytics.dashboard", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/dashboard.sql", "/api/analytics/dashboard"),
)

def get_operation(operation_id: str) -> Operation | None:
    return next((item for item in OPERATIONS if item.id == operation_id), None)

def operation_data() -> list[dict]:
    return [asdict(item) for item in OPERATIONS]
