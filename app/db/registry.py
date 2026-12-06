"""Registry là danh sách cho phép duy nhất để API thực thi SQL."""

from dataclasses import dataclass, replace
from typing import Literal

OperationStatus = Literal["PENDING", "IMPLEMENTED"]
OperationKind = Literal["query", "write", "function", "procedure"]
# Dấu hiệu MISSING riêng: không truyền tham số khác với truyền NULL tường minh.
MISSING = object()


@dataclass(frozen=True)
class ParamSpec:
    """Hợp đồng của một tham số: bắt buộc, cho phép NULL và giá trị mặc định là ba thuộc tính độc lập."""

    name: str
    type: Literal["string", "integer", "decimal", "boolean", "date", "time", "timestamp", "json", "lines"]
    required: bool = False
    nullable: bool = False
    default: object = MISSING


@dataclass(frozen=True)
class Operation:
    """Siêu dữ liệu danh sách được phép, liên kết operation công khai với file SQL trong repository."""

    id: str
    module: str
    owner: str
    path: str
    api: str
    method: str
    kind: OperationKind = "query"
    status: OperationStatus = "PENDING"
    description: str = ""
    required_params: tuple[str, ...] = ()
    allow_get: bool = False
    params: tuple[ParamSpec, ...] = ()


# Đặc tả tham số theo module: API không chấp nhận tham số ngoài danh sách này.
PARAMS: dict[str, tuple[ParamSpec, ...]] = {
    "sales.list_orders": (
        ParamSpec("branch_id", "string", default=None),
        ParamSpec("date_from", "date", default=None),
        ParamSpec("date_to", "date", default=None),
        ParamSpec("status", "string", default=None),
    ),
    "sales.order_detail": (
        ParamSpec("order_id", "string", True),
    ),
    "sales.create_draft": (
        ParamSpec("branch_id", "string", True),
        ParamSpec("employee_id", "string", True),
        ParamSpec("sales_channel", "string", True),
        ParamSpec("customer", "json"),
    ),
    "sales.add_line": (
        ParamSpec("order_id", "string", True),
        ParamSpec("product_id", "string", True),
        ParamSpec("quantity", "integer", True),
        ParamSpec("parent_line", "integer"),
        ParamSpec("note", "string"),
    ),
    "sales.update_line": (
        ParamSpec("order_id", "string", True),
        ParamSpec("line_no", "integer", True),
        ParamSpec("quantity", "integer"),
        ParamSpec("note", "string"),
    ),
    "sales.delete_line": (
        ParamSpec("order_id", "string", True),
        ParamSpec("line_no", "integer", True),
    ),
    "sales.update_order": (
        ParamSpec("order_id", "string", True),
        ParamSpec("sales_channel", "string"),
        ParamSpec("discount_type", "string"),
        ParamSpec("discount_value", "decimal"),
        ParamSpec("customer", "json"),
    ),
    "sales.confirm_order": (
        ParamSpec("order_id", "string", True),
        ParamSpec("employee_id", "string", True),
    ),
    "sales.pay_order": (
        ParamSpec("order_id", "string", True),
        ParamSpec("payment_method", "string", True),
        ParamSpec("reference", "string"),
    ),
    "sales.change_status": (
        ParamSpec("order_id", "string", True),
        ParamSpec("status", "string", True),
        ParamSpec("employee_id", "string", True),
    ),
    "inventory.list_products": (
        ParamSpec("status", "string"),
    ),
    "inventory.product_detail": (
        ParamSpec("product_id", "string", True),
    ),
    "inventory.save_product": (
        ParamSpec("product", "json", True),
    ),
    "inventory.list_ingredients": (
        ParamSpec("status", "string"),
    ),
    "inventory.save_ingredient": (
        ParamSpec("ingredient", "json", True),
    ),
    "inventory.save_recipe": (
        ParamSpec("product_id", "string", True),
        ParamSpec("lines", "lines", True),
    ),
    "inventory.list_suppliers": (
        ParamSpec("status", "string"),
    ),
    "inventory.save_supplier": (
        ParamSpec("supplier", "json", True),
    ),
    "inventory.list_receipts": (
        ParamSpec("branch_id", "string"),
        ParamSpec("date_from", "date"),
        ParamSpec("date_to", "date"),
    ),
    "inventory.receipt_detail": (
        ParamSpec("receipt_id", "string", True),
    ),
    "inventory.create_receipt": (
        ParamSpec("receipt", "json", True),
        ParamSpec("lines", "lines", True),
    ),
    "inventory.list_stock": (
        ParamSpec("branch_id", "string"),
    ),
    "inventory.update_threshold": (
        ParamSpec("branch_id", "string", True),
        ParamSpec("ingredient_id", "string", True),
        ParamSpec("minimum_threshold", "decimal", True),
    ),
    "inventory.low_stock": (
        ParamSpec("branch_id", "string"),
    ),
    "hr.list_branches": (
        ParamSpec("status", "string"),
    ),
    "hr.save_branch": (
        ParamSpec("branch", "json", True),
    ),
    "hr.list_employees": (
        ParamSpec("branch_id", "string"),
    ),
    "hr.employee_detail": (
        ParamSpec("employee_id", "string", True),
    ),
    "hr.save_employee": (
        ParamSpec("employee", "json", True),
    ),
    "hr.management_tree": (
        ParamSpec("employee_id", "string"),
    ),
    "hr.list_permissions": (
        ParamSpec("employee_id", "string", True),
    ),
    "hr.save_permissions": (
        ParamSpec("employee_id", "string", True),
        ParamSpec("permissions", "lines", True),
    ),
    "hr.list_assignments": (
        ParamSpec("employee_id", "string"),
        ParamSpec("branch_id", "string"),
        ParamSpec("work_date", "date"),
    ),
    "hr.save_assignment": (
        ParamSpec("assignment", "json", True),
    ),
    "analytics.dashboard": (
        ParamSpec("branch_id", "string"),
        ParamSpec("date_from", "date"),
        ParamSpec("date_to", "date"),
    ),
    "analytics.revenue": (
        ParamSpec("branch_id", "string"),
        ParamSpec("date_from", "date", True),
        ParamSpec("date_to", "date", True),
        ParamSpec("group_by", "string", True),
    ),
    "analytics.top_products": (
        ParamSpec("branch_id", "string"),
        ParamSpec("date_from", "date"),
        ParamSpec("date_to", "date"),
    ),
    "analytics.inventory_flow": (
        ParamSpec("branch_id", "string"),
        ParamSpec("date_from", "date"),
        ParamSpec("date_to", "date"),
    ),
}


def register_operation(
    id: str,
    module: str,
    owner: str,
    path: str,
    description: str,
    status: OperationStatus = "PENDING",
) -> Operation:
    """Gắn contract tham số vào SQL thực thi và mặc định để operation chờ triển khai."""

    kind: OperationKind = "query" if "/queries/" in path else "procedure"
    # File SQL luôn nhận đủ chỗ giữ chỗ; giá trị mặc định tường minh được giữ cho contract sau này.
    specs = tuple(
        replace(
            item,
            nullable=True,
            default=None if item.default is MISSING else item.default,
        )
        if not item.required and not item.nullable
        else item
        for item in PARAMS[id]
    )
    return Operation(id, module, owner, path, "/api/operations/{operation_id}", "POST", kind, status, description, required_params=tuple(item.name for item in specs if item.required), params=specs)


# system.list_tables là metadata; 38 operation nghiệp vụ bên dưới được kích hoạt
# ở cuối file. PENDING/IMPLEMENTED là trạng thái Registry, không phải trạng thái DB.
OPERATIONS = (
    # Metadata kỹ thuật
    Operation(
        "system.list_tables",
        "system",
        "Foundation",
        "database/technical/list_tables.sql",
        "/api/system/schema",
        "GET",
        "query",
        "IMPLEMENTED",
        "Đọc metadata 13 bảng nghiệp vụ.",
        (),
        True,
    ),
    # Nghiệp vụ Sales
    register_operation(
        "sales.list_orders",
        "sales",
        "Hoàng Hoài Nam",
        "database/modules/sales/queries/list_orders.sql",
        "Danh sách đơn hàng có bộ lọc.",
    ),
    register_operation(
        "sales.order_detail",
        "sales",
        "Hoàng Hoài Nam",
        "database/modules/sales/queries/order_detail.sql",
        "Chi tiết đơn và các dòng món.",
    ),
    register_operation(
        "sales.create_draft",
        "sales",
        "Hoàng Hoài Nam",
        "database/modules/sales/procedures/create_draft.sql",
        "Tạo đơn nháp.",
    ),
    register_operation(
        "sales.add_line",
        "sales",
        "Hoàng Hoài Nam",
        "database/modules/sales/procedures/add_line.sql",
        "Thêm dòng đơn hoặc topping.",
    ),
    register_operation(
        "sales.update_line",
        "sales",
        "Hoàng Hoài Nam",
        "database/modules/sales/procedures/update_line.sql",
        "Cập nhật dòng đơn.",
    ),
    register_operation(
        "sales.delete_line",
        "sales",
        "Hoàng Hoài Nam",
        "database/modules/sales/procedures/delete_line.sql",
        "Xóa dòng đơn.",
    ),
    register_operation(
        "sales.update_order",
        "sales",
        "Hoàng Hoài Nam",
        "database/modules/sales/procedures/update_order.sql",
        "Cập nhật khách, kênh bán và giảm giá.",
    ),
    register_operation(
        "sales.confirm_order",
        "sales",
        "Hoàng Hoài Nam",
        "database/modules/sales/procedures/confirm_order.sql",
        "Xác nhận đơn.",
    ),
    register_operation("sales.pay_order",
        "sales",
        "Hoàng Hoài Nam",
        "database/modules/sales/procedures/pay_order.sql",
        "Thanh toán đơn.",
    ),
    register_operation(
        "sales.change_status",
        "sales",
        "Hoàng Hoài Nam",
        "database/modules/sales/procedures/change_status.sql",
        "Chế biến, hoàn tất hoặc hủy đơn.",
    ),
    # Nghiệp vụ Inventory
    register_operation(
        "inventory.list_products",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/queries/list_products.sql",
        "Danh sách sản phẩm.",
    ),
    register_operation(
        "inventory.product_detail",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/queries/product_detail.sql",
        "Chi tiết sản phẩm và công thức.",
    ),
    register_operation(
        "inventory.save_product",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/procedures/save_product.sql",
        "Thêm hoặc sửa sản phẩm.",
    ),
    register_operation(
        "inventory.list_ingredients",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/queries/list_ingredients.sql",
        "Danh sách nguyên liệu.",
    ),
    register_operation(
        "inventory.save_ingredient",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/procedures/save_ingredient.sql",
        "Thêm hoặc sửa nguyên liệu.",
    ),
    register_operation(
        "inventory.save_recipe",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/procedures/save_recipe.sql",
        "Cập nhật công thức.",
    ),
    register_operation(
        "inventory.list_suppliers",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/queries/list_suppliers.sql",
        "Danh sách nhà cung cấp.",
    ),
    register_operation(
        "inventory.save_supplier",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/procedures/save_supplier.sql",
        "Thêm hoặc sửa nhà cung cấp.",
    ),
    register_operation(
        "inventory.list_receipts",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/queries/list_receipts.sql",
        "Danh sách phiếu nhập.",
    ),
    register_operation(
        "inventory.receipt_detail",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/queries/receipt_detail.sql",
        "Chi tiết phiếu nhập.",
    ),
    register_operation(
        "inventory.create_receipt",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/procedures/create_receipt.sql",
        "Tạo phiếu nhập nhiều dòng.",
    ),
    register_operation(
        "inventory.list_stock",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/queries/list_stock.sql",
        "Tồn theo chi nhánh.",
    ),
    register_operation(
        "inventory.update_threshold",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/procedures/update_threshold.sql",
        "Cập nhật ngưỡng tồn.",
    ),
    register_operation(
        "inventory.low_stock",
        "inventory",
        "Lê Nguyễn Trung Kiên",
        "database/modules/inventory/queries/low_stock.sql",
        "Cảnh báo dưới ngưỡng.",
    ),
    # Nghiệp vụ HR
    register_operation(
        "hr.list_branches",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/queries/list_branches.sql",
        "Danh sách chi nhánh.",
    ),
    register_operation(
        "hr.save_branch",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/procedures/save_branch.sql",
        "Thêm hoặc sửa chi nhánh.",
    ),
    register_operation(
        "hr.list_employees",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/queries/list_employees.sql",
        "Danh sách nhân viên.",
    ),
    register_operation(
        "hr.employee_detail",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/queries/employee_detail.sql",
        "Chi tiết nhân viên.",
    ),
    register_operation(
        "hr.save_employee",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/procedures/save_employee.sql",
        "Thêm hoặc sửa nhân viên.",
    ),
    register_operation(
        "hr.management_tree",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/queries/management_tree.sql",
        "Cây quản lý.",
    ),
    register_operation(
        "hr.list_permissions",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/queries/list_permissions.sql",
        "Quyền thao tác.",
    ),
    register_operation(
        "hr.save_permissions",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/procedures/save_permissions.sql",
        "Cập nhật quyền thao tác.",
    ),
    register_operation(
        "hr.list_assignments",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/queries/list_assignments.sql",
        "Danh sách phân công.",
    ),
    register_operation(
        "hr.save_assignment",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/procedures/save_assignment.sql",
        "Tạo hoặc sửa phân công.",
    ),
    # Báo cáo Analytics
    register_operation(
        "analytics.dashboard",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/queries/dashboard.sql",
        "Tổng quan hệ thống.",
    ),
    register_operation(
        "analytics.revenue",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/queries/revenue.sql",
        "Doanh thu ngày, chi nhánh và kênh.",
    ),
    register_operation(
        "analytics.top_products",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/queries/top_products.sql",
        "Sản phẩm bán chạy.",
    ),
    register_operation(
        "analytics.inventory_flow",
        "hr_analytics",
        "Lê Ngọc Hiển",
        "database/modules/hr_analytics/queries/inventory_flow.sql",
        "Nhập, tiêu hao và tồn.",
    ),
)

# Danh sách 38 operation đã có SQL thực thi và được nghiệm thu. Việc đánh dấu
# IMPLEMENTED không cấp quyền chạy SQL ngoài danh sách cho phép ở trên.
IMPLEMENTED_BUSINESS_IDS = {
    "sales.list_orders", "sales.order_detail", "sales.create_draft", "sales.add_line",
    "sales.update_line", "sales.delete_line", "sales.update_order", "sales.confirm_order",
    "sales.pay_order", "sales.change_status",
    "inventory.list_products", "inventory.product_detail", "inventory.save_product",
    "inventory.list_ingredients", "inventory.save_ingredient", "inventory.save_recipe",
    "inventory.list_suppliers", "inventory.save_supplier", "inventory.list_receipts",
    "inventory.receipt_detail", "inventory.create_receipt", "inventory.list_stock",
    "inventory.update_threshold", "inventory.low_stock",
    "hr.list_branches", "hr.save_branch", "hr.list_employees", "hr.employee_detail",
    "hr.save_employee", "hr.management_tree", "hr.list_permissions", "hr.save_permissions",
    "hr.list_assignments", "hr.save_assignment",
    "analytics.dashboard", "analytics.revenue", "analytics.top_products",
    "analytics.inventory_flow",
}
OPERATIONS = tuple(
    replace(operation, status="IMPLEMENTED")
    if operation.id in IMPLEMENTED_BUSINESS_IDS else operation
    for operation in OPERATIONS
)


def get_operation(operation_id: str) -> Operation | None:
    return next((item for item in OPERATIONS if item.id == operation_id), None)


def operation_data() -> list[dict]:
    """Chỉ trả về siêu dữ liệu an toàn cho JSON; giá trị đánh dấu MISSING chỉ dùng khi kiểm tra nội bộ."""
    result = []
    for operation in OPERATIONS:
        params = []
        for spec in operation.params:
            has_default = spec.default is not MISSING
            params.append({
                "name": spec.name,
                "type": spec.type,
                "required": spec.required,
                "nullable": spec.nullable,
                "has_default": has_default,
                "default": spec.default if has_default else None,
            })
        result.append({
            "id": operation.id, "module": operation.module, "owner": operation.owner,
            "path": operation.path, "api": operation.api, "method": operation.method,
            "kind": operation.kind, "status": operation.status, "description": operation.description,
            "required_params": list(operation.required_params), "allow_get": operation.allow_get,
            "params": params,
        })
    return result
