"""Registry là danh sách cho phép duy nhất để API thực thi SQL."""

from dataclasses import dataclass, replace
from typing import Literal

OperationStatus = Literal["PENDING", "IMPLEMENTED"]
OperationKind = Literal["query", "write", "function", "procedure"]
MISSING = object()


@dataclass(frozen=True)
class ParamSpec:
    name: str
    type: Literal["string", "integer", "decimal", "boolean", "date", "time", "timestamp", "json", "lines"]
    required: bool = False
    nullable: bool = False
    default: object = MISSING


@dataclass(frozen=True)
class Operation:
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


PARAMS: dict[str, tuple[ParamSpec, ...]] = {
    "sales.list_orders": (ParamSpec("branch_id", "string", default=None), ParamSpec("date_from", "date", default=None), ParamSpec("date_to", "date", default=None), ParamSpec("status", "string", default=None)),
    "sales.order_detail": (ParamSpec("order_id", "string", True),),
    "sales.create_draft": (ParamSpec("branch_id", "string", True), ParamSpec("employee_id", "string", True), ParamSpec("sales_channel", "string", True), ParamSpec("customer", "json")),
    "sales.add_line": (ParamSpec("order_id", "string", True), ParamSpec("product_id", "string", True), ParamSpec("quantity", "integer", True), ParamSpec("parent_line", "integer"), ParamSpec("note", "string")),
    "sales.update_line": (ParamSpec("order_id", "string", True), ParamSpec("line_no", "integer", True), ParamSpec("quantity", "integer"), ParamSpec("note", "string")),
    "sales.delete_line": (ParamSpec("order_id", "string", True), ParamSpec("line_no", "integer", True)),
    "sales.update_order": (ParamSpec("order_id", "string", True), ParamSpec("discount_type", "string"), ParamSpec("discount_value", "decimal"), ParamSpec("customer", "json")),
    "sales.confirm_order": (ParamSpec("order_id", "string", True), ParamSpec("employee_id", "string", True)),
    "sales.pay_order": (ParamSpec("order_id", "string", True), ParamSpec("payment_method", "string", True), ParamSpec("reference", "string")),
    "sales.change_status": (ParamSpec("order_id", "string", True), ParamSpec("status", "string", True), ParamSpec("employee_id", "string", True)),
    "inventory.list_products": (ParamSpec("status", "string"),), "inventory.product_detail": (ParamSpec("product_id", "string", True),),
    "inventory.save_product": (ParamSpec("product", "json", True),), "inventory.list_ingredients": (ParamSpec("status", "string"),),
    "inventory.save_ingredient": (ParamSpec("ingredient", "json", True),), "inventory.save_recipe": (ParamSpec("product_id", "string", True), ParamSpec("lines", "lines", True)),
    "inventory.list_suppliers": (ParamSpec("status", "string"),), "inventory.save_supplier": (ParamSpec("supplier", "json", True),),
    "inventory.list_receipts": (ParamSpec("branch_id", "string"), ParamSpec("date_from", "date"), ParamSpec("date_to", "date")), "inventory.receipt_detail": (ParamSpec("receipt_id", "string", True),),
    "inventory.create_receipt": (ParamSpec("receipt", "json", True), ParamSpec("lines", "lines", True)), "inventory.list_stock": (ParamSpec("branch_id", "string"),),
    "inventory.update_threshold": (ParamSpec("branch_id", "string", True), ParamSpec("ingredient_id", "string", True), ParamSpec("minimum_threshold", "decimal", True)), "inventory.low_stock": (ParamSpec("branch_id", "string"),),
    "hr.list_branches": (ParamSpec("status", "string"),), "hr.save_branch": (ParamSpec("branch", "json", True),), "hr.list_employees": (ParamSpec("branch_id", "string"),),
    "hr.employee_detail": (ParamSpec("employee_id", "string", True),), "hr.save_employee": (ParamSpec("employee", "json", True),), "hr.management_tree": (ParamSpec("employee_id", "string"),),
    "hr.list_permissions": (ParamSpec("employee_id", "string", True),), "hr.save_permissions": (ParamSpec("employee_id", "string", True), ParamSpec("permissions", "lines", True)),
    "hr.list_assignments": (ParamSpec("employee_id", "string"), ParamSpec("branch_id", "string"), ParamSpec("work_date", "date")), "hr.save_assignment": (ParamSpec("assignment", "json", True),),
    "analytics.dashboard": (ParamSpec("branch_id", "string"), ParamSpec("date_from", "date"), ParamSpec("date_to", "date")), "analytics.revenue": (ParamSpec("branch_id", "string"), ParamSpec("date_from", "date", True), ParamSpec("date_to", "date", True), ParamSpec("group_by", "string", True)),
    "analytics.top_products": (ParamSpec("branch_id", "string"), ParamSpec("date_from", "date"), ParamSpec("date_to", "date")), "analytics.inventory_flow": (ParamSpec("branch_id", "string"), ParamSpec("date_from", "date"), ParamSpec("date_to", "date")),
}


def pending(
    id: str,
    module: str,
    owner: str,
    path: str,
    method: str,
    description: str,
    status: OperationStatus = "PENDING",
) -> Operation:
    kind: OperationKind = "query" if "/queries/" in path else "procedure"
    # SQL file luôn nhận đủ placeholder: tham số tùy chọn mặc định NULL nếu contract không nêu giá trị khác.
    specs = tuple(replace(item, nullable=True, default=None) if not item.required else item for item in PARAMS[id])
    # API nghiệp vụ dùng POST thống nhất; `method` giữ tương thích khai báo cũ.
    return Operation(id, module, owner, path, "/api/operations/{operation_id}", "POST", kind, status, description, required_params=tuple(item.name for item in specs if item.required), params=specs)


OPERATIONS = (
    Operation("system.table_counts", "system", "Foundation", "database/technical/table_counts.sql", "/api/system/schema", "GET", "query", "IMPLEMENTED", "Đọc metadata 13 bảng nghiệp vụ.", (), True),
    Operation("system.echo", "system", "Foundation", "database/technical/echo.sql", "/api/operations/system.echo", "POST", "query", "IMPLEMENTED", "Kiểm tra binding tham số và luồng API → PostgreSQL.", ("message",), False, (ParamSpec("message", "string", True),)),
    Operation("system.block_comment_echo", "system", "Foundation", "database/technical/block_comment_echo.sql", "/api/operations/system.block_comment_echo", "POST", "query", "IMPLEMENTED", "Regression test block comment.", ("message",), False, (ParamSpec("message", "string", True),)),
    Operation("system.typed_params", "system", "Foundation", "database/technical/typed_params.sql", "/api/operations/system.typed_params", "POST", "query", "IMPLEMENTED", "Kiểm tra Decimal, ngày và JSONB.", ("amount", "day", "payload"), False, (ParamSpec("amount", "decimal", True), ParamSpec("day", "date", True), ParamSpec("payload", "json", True))),
    pending("sales.list_orders", "sales", "Hoàng Hoài Nam", "database/modules/sales/queries/list_orders.sql", "GET", "Danh sách đơn hàng có bộ lọc."),
    pending("sales.order_detail", "sales", "Hoàng Hoài Nam", "database/modules/sales/queries/order_detail.sql", "GET", "Chi tiết đơn và các dòng món."),
    pending("sales.create_draft", "sales", "Hoàng Hoài Nam", "database/modules/sales/procedures/create_draft.sql", "POST", "Tạo đơn nháp."),
    pending("sales.add_line", "sales", "Hoàng Hoài Nam", "database/modules/sales/procedures/add_line.sql", "POST", "Thêm dòng đơn hoặc topping."),
    pending("sales.update_line", "sales", "Hoàng Hoài Nam", "database/modules/sales/procedures/update_line.sql", "PATCH", "Cập nhật dòng đơn."),
    pending("sales.delete_line", "sales", "Hoàng Hoài Nam", "database/modules/sales/procedures/delete_line.sql", "DELETE", "Xóa dòng đơn."),
    pending("sales.update_order", "sales", "Hoàng Hoài Nam", "database/modules/sales/procedures/update_order.sql", "PATCH", "Cập nhật khách, kênh bán và giảm giá."),
    pending("sales.confirm_order", "sales", "Hoàng Hoài Nam", "database/modules/sales/procedures/confirm_order.sql", "POST", "Xác nhận đơn."),
    pending("sales.pay_order", "sales", "Hoàng Hoài Nam", "database/modules/sales/procedures/pay_order.sql", "POST", "Thanh toán đơn."),
    pending("sales.change_status", "sales", "Hoàng Hoài Nam", "database/modules/sales/procedures/change_status.sql", "POST", "Chế biến, hoàn tất hoặc hủy đơn."),
    pending("inventory.list_products", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/queries/list_products.sql", "GET", "Danh sách sản phẩm."),
    pending("inventory.product_detail", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/queries/product_detail.sql", "GET", "Chi tiết sản phẩm và công thức."),
    pending("inventory.save_product", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/procedures/save_product.sql", "POST", "Thêm hoặc sửa sản phẩm."),
    pending("inventory.list_ingredients", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/queries/list_ingredients.sql", "GET", "Danh sách nguyên liệu."),
    pending("inventory.save_ingredient", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/procedures/save_ingredient.sql", "POST", "Thêm hoặc sửa nguyên liệu."),
    pending("inventory.save_recipe", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/procedures/save_recipe.sql", "POST", "Cập nhật công thức."),
    pending("inventory.list_suppliers", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/queries/list_suppliers.sql", "GET", "Danh sách nhà cung cấp."),
    pending("inventory.save_supplier", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/procedures/save_supplier.sql", "POST", "Thêm hoặc sửa nhà cung cấp."),
    pending("inventory.list_receipts", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/queries/list_receipts.sql", "GET", "Danh sách phiếu nhập."),
    pending("inventory.receipt_detail", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/queries/receipt_detail.sql", "GET", "Chi tiết phiếu nhập."),
    pending("inventory.create_receipt", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/procedures/create_receipt.sql", "POST", "Tạo phiếu nhập nhiều dòng."),
    pending("inventory.list_stock", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/queries/list_stock.sql", "GET", "Tồn theo chi nhánh."),
    pending("inventory.update_threshold", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/procedures/update_threshold.sql", "PATCH", "Cập nhật ngưỡng tồn."),
    pending("inventory.low_stock", "inventory", "Lê Nguyễn Trung Kiên", "database/modules/inventory/queries/low_stock.sql", "GET", "Cảnh báo dưới ngưỡng."),
    pending("hr.list_branches", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/list_branches.sql", "GET", "Danh sách chi nhánh."),
    pending("hr.save_branch", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/procedures/save_branch.sql", "POST", "Thêm hoặc sửa chi nhánh."),
    pending("hr.list_employees", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/list_employees.sql", "GET", "Danh sách nhân viên."),
    pending("hr.employee_detail", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/employee_detail.sql", "GET", "Chi tiết nhân viên."),
    pending("hr.save_employee", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/procedures/save_employee.sql", "POST", "Thêm hoặc sửa nhân viên."),
    pending("hr.management_tree", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/management_tree.sql", "GET", "Cây quản lý."),
    pending("hr.list_permissions", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/list_permissions.sql", "GET", "Quyền thao tác."),
    pending("hr.save_permissions", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/procedures/save_permissions.sql", "PUT", "Cập nhật quyền thao tác."),
    pending("hr.list_assignments", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/list_assignments.sql", "GET", "Danh sách phân công."),
    pending("hr.save_assignment", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/procedures/save_assignment.sql", "POST", "Tạo hoặc sửa phân công."),
    pending("analytics.dashboard", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/dashboard.sql", "GET", "Tổng quan hệ thống."),
    pending("analytics.revenue", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/revenue.sql", "GET", "Doanh thu ngày, chi nhánh và kênh."),
    pending("analytics.top_products", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/top_products.sql", "GET", "Sản phẩm bán chạy."),
    pending("analytics.inventory_flow", "hr_analytics", "Lê Ngọc Hiển", "database/modules/hr_analytics/queries/inventory_flow.sql", "GET", "Nhập, tiêu hao và tồn."),
)


def get_operation(operation_id: str) -> Operation | None:
    return next((item for item in OPERATIONS if item.id == operation_id), None)


def operation_data() -> list[dict]:
    """Chỉ trả metadata JSON-safe; sentinel chỉ tồn tại trong validation nội bộ."""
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
