# Hợp đồng tích hợp SQL

`app/db/registry.py` là nguồn tên operation, file SQL và kiểu tham số có hiệu lực. Tài liệu này bổ sung ý nghĩa, đầu ra và tiêu chí để ba module có thể triển khai độc lập. Mọi operation nghiệp vụ hiện là `PENDING`; file skeleton chỉ là comment, không được đánh dấu `IMPLEMENTED` trước khi có SQL, test và review.

## Quy ước chung

- API: `POST /api/operations/{operation_id}`, body `{"params": {...}}`. Backend chuyển `decimal` thành `Decimal`, `date`/`time`/`timestamp` thành kiểu Python tương ứng và object/list thành `Jsonb`.
- Kiểu: `string`, `integer`, `decimal`, `boolean`, `date` (`YYYY-MM-DD`), `time` (`HH:MM[:SS]`), `timestamp` (ISO-8601), `json` (object), `lines` (mảng object). Chuỗi mã và SĐT luôn giữ dạng `string`.
- Tham số không bắt buộc được truyền `NULL` nếu Registry có default `NULL`; SQL phải nhận đúng named placeholder. Không thêm placeholder ngoài Registry nếu chưa thống nhất với leader.
- Đầu ra query là nhiều dòng; procedure trả một dòng trạng thái hoặc object đã ghi. Cột đề xuất dưới đây là contract hiển thị, trường nào có dấu **Xác nhận leader** chưa được coi là quyết định cuối cùng.
- DDL tạo View, Function, Procedure, Trigger, Index phải ở migration mới đã review. File operation runtime chỉ gọi/query object đã cài. Executor mở transaction kỹ thuật và commit/rollback một lần; procedure không tự `COMMIT`/`ROLLBACK` trái contract.

## Cấu trúc JSON dùng chung

| Object | Trường contract tối thiểu | Cần leader xác nhận |
|---|---|---|
| `customer` | `name:string?`, `phone:string?`, `delivery_address:string?` | tên placeholder/cột cuối cùng cho đơn giao hàng |
| `product` | `product_id:string?`, `name:string`, `size:string`, `type:string`, `description:string?`, `status:string`, `price:decimal` | mã khi tạo mới và miền status/type |
| `ingredient` | `ingredient_id:string?`, `name:string`, `unit:string`, `storage:string?`, `status:string` | mã khi tạo mới, tên unit/status |
| `supplier` | `supplier_id:string?`, `name:string`, `phone:string?`, `email:string?`, `address:string?`, `status:string` | nullable email/phone và mã khi tạo |
| `receipt` | `receipt_id:string?`, `supplier_id:string`, `branch_id:string`, `employee_id:string`, `received_at:timestamp`, `note:string?` | sinh mã phiếu ở SQL hay API |
| `lines` công thức | từng object: `ingredient_id:string`, `quantity:decimal` | thay thế toàn bộ hay cập nhật chênh lệch |
| `lines` phiếu nhập | từng object: `ingredient_id:string`, `quantity:decimal`, `unit_price:decimal` | quyết định chung với leader trước khi làm procedure |
| `assignment` | `employee_id:string`, `assignment_no:integer?`, `branch_id:string`, `work_date:date`, `start_time:time`, `end_time:time`, `task:string?` | sinh `assignment_no`, cho phép sửa khóa hay không |

## Sales - Hoàng Hoài Nam

| Operation / file | Input | Output tối thiểu | R/B, transaction, nghiệm thu |
|---|---|---|---|
| `sales.list_orders` `queries/list_orders.sql` | `branch_id?`, `date_from?`, `date_to?`, `status?` | `order_id`, `created_at`, `service_no`, `branch_id`, `employee_id`, `sales_channel`, `order_status`, `payment_status` | R6,R9,R15; lọc NULL đúng, không ghi; **xác nhận** tên cột UI. |
| `sales.order_detail` `queries/order_detail.sql` | `order_id` | header đơn, khách, giảm giá, thanh toán; `line_no`, `product_id`, `quantity`, `unit_price`, `parent_line`, `note` | R6-R10,B06-B11; không ghi; topping phải cùng đơn. |
| `sales.create_draft` `procedures/create_draft.sql` | `branch_id`, `employee_id`, `sales_channel`, `customer?` | `order_id`, `service_no`, `order_status`, `created_at` | R6,B02,B09; transaction có; kiểm quyền/phân công HR và số phục vụ. **Xác nhận** sinh mã/serial. |
| `sales.add_line` `procedures/add_line.sql` | `order_id`, `product_id`, `quantity`, `parent_line?`, `note?` | `order_id`, `line_no`, `product_id`, `quantity`, `parent_line`, `order_status` | R7,B06,B11; transaction có; test topping sai cha, đồ uống số lượng khác 1. |
| `sales.update_line` `procedures/update_line.sql` | `order_id`, `line_no`, `quantity?`, `note?` | dòng sau cập nhật | R7,B06,B11; transaction có; từ chối đơn đã thanh toán. |
| `sales.delete_line` `procedures/delete_line.sql` | `order_id`, `line_no` | `order_id`, `line_no`, `deleted:boolean` | R7,B11; transaction có; từ chối xóa cha còn topping hoặc quy định xử lý cần **leader xác nhận**. |
| `sales.update_order` `procedures/update_order.sql` | `order_id`, `discount_type?`, `discount_value?`, `customer?` | `order_id`, `discount_type`, `discount_value`, `actual_discount`, `amount_due` | R6,R8,R10,B08-B11; transaction có; **xác nhận** bổ sung `sales_channel` nếu UI cho phép đổi kênh. |
| `sales.confirm_order` `procedures/confirm_order.sql` | `order_id`, `employee_id` | `order_id`, `order_status`, `confirmed_at?`, `merchandise_amount`, `actual_discount`, `amount_due` | R7,R9,R10,B02,B06,B11; transaction có; chốt giá và có món chính. |
| `sales.pay_order` `procedures/pay_order.sql` | `order_id`, `payment_method`, `reference?` | `order_id`, `payment_status`, `paid_at`, `amount_due` | R9-R10,B10-B11; transaction/locking có; test thanh toán đồng thời, đúng trạng thái. |
| `sales.change_status` `procedures/change_status.sql` | `order_id`, `status`, `employee_id` | `order_id`, `order_status`, `payment_status` | R9,B02,B10-B11; transaction có; chỉ luồng hợp lệ nháp/xác nhận/chế biến/hoàn tất/hủy. |

## Inventory - Lê Nguyễn Trung Kiên

| Operation / file | Input | Output tối thiểu | R/B, transaction, nghiệm thu |
|---|---|---|---|
| `inventory.list_products` `queries/list_products.sql` | `status?` | `product_id`, `name`, `size`, `type`, `price`, `status` | R5,B05; không ghi; **xác nhận** miền status. |
| `inventory.product_detail` `queries/product_detail.sql` | `product_id` | product fields, `ingredient_id`, `quantity`, `unit` | R5,R12,B07; không ghi; hiển thị cả công thức. |
| `inventory.save_product` `procedures/save_product.sql` | `product:json` | product đã lưu | R5,B05,B11,B13; transaction có; không hồi tố sản phẩm đã dùng. |
| `inventory.list_ingredients` `queries/list_ingredients.sql` | `status?` | `ingredient_id`, `name`, `unit`, `storage`, `status` | R11; không ghi. |
| `inventory.save_ingredient` `procedures/save_ingredient.sql` | `ingredient:json` | ingredient đã lưu | R11,B11-B13; transaction có; không đổi đơn vị khi đã phát sinh. |
| `inventory.save_recipe` `procedures/save_recipe.sql` | `product_id`, `lines:lines` | `product_id`, `line_count`, `updated:boolean` | R12,B05,B07,B13; transaction có; tối thiểu một nguyên liệu, định lượng dương. |
| `inventory.list_suppliers` `queries/list_suppliers.sql` | `status?` | `supplier_id`, `name`, `phone`, `email`, `address`, `status` | R13; không ghi. |
| `inventory.save_supplier` `procedures/save_supplier.sql` | `supplier:json` | supplier đã lưu | R13,B11; transaction có; chỉ ngừng dùng khi đã phát sinh. |
| `inventory.list_receipts` `queries/list_receipts.sql` | `branch_id?`, `date_from?`, `date_to?` | `receipt_id`, `received_at`, `supplier_id`, `branch_id`, `employee_id`, `note` | R13,B02; không ghi. |
| `inventory.receipt_detail` `queries/receipt_detail.sql` | `receipt_id` | header và `ingredient_id`, `quantity`, `unit_price` | R13-R14,B12; không ghi. |
| `inventory.create_receipt` `procedures/create_receipt.sql` | `receipt:json`, `lines:lines` | `receipt_id`, `received_at`, `line_count` | R13-R14,B02,B05,B12; transaction có; HR quyền/phân công và ít nhất một dòng. |
| `inventory.list_stock` `queries/list_stock.sql` | `branch_id?` | `branch_id`, `ingredient_id`, `unit`, `quantity_received`, `quantity_consumed`, `quantity_remaining`, `minimum_threshold`, `below_threshold` | R15,B07,B13; không ghi/lưu tồn suy diễn. |
| `inventory.update_threshold` `procedures/update_threshold.sql` | `branch_id`, `ingredient_id`, `minimum_threshold` | cặp tồn và ngưỡng mới | R15,B05; transaction có; ngưỡng không âm. |
| `inventory.low_stock` `queries/low_stock.sql` | `branch_id?` | cùng cột `list_stock`, chỉ dòng dưới ngưỡng | R15,B13; không ghi. |

## HR & Analytics - Lê Ngọc Hiển

| Operation / file | Input | Output tối thiểu | R/B, transaction, nghiệm thu |
|---|---|---|---|
| `hr.list_branches` `queries/list_branches.sql` | `status?` | `branch_id`, `name`, `address`, `phone`, `opened_on`, `status`, `manager_id` | R1; không ghi. |
| `hr.save_branch` `procedures/save_branch.sql` | `branch:json` | branch đã lưu | R1,B02; transaction có; FK vòng cần transaction khởi tạo với `save_employee`. |
| `hr.list_employees` `queries/list_employees.sql` | `branch_id?` | `employee_id`, `name`, `phone`, `email`, `branch_id`, `manager_id`, `role`, `salary`, `status` | R2-R3; không ghi. |
| `hr.employee_detail` `queries/employee_detail.sql` | `employee_id` | employee, cấp trên, branch, permissions | R2-R3; không ghi. |
| `hr.save_employee` `procedures/save_employee.sql` | `employee:json` | employee đã lưu | R2-R3,B02-B05; transaction có; không self/cycle. |
| `hr.management_tree` `queries/management_tree.sql` | `employee_id?` | `employee_id`, `manager_id`, `depth`, `path` **xác nhận leader** | R3,B03; Recursive CTE; không ghi. |
| `hr.list_permissions` `queries/list_permissions.sql` | `employee_id` | `employee_id`, `permission` | R2,B02; không ghi. |
| `hr.save_permissions` `procedures/save_permissions.sql` | `employee_id`, `permissions:lines` | `employee_id`, `permission_count` | R2,B02; transaction có; **xác nhận** shape mỗi line `{permission:string}`. |
| `hr.list_assignments` `queries/list_assignments.sql` | `employee_id?`, `branch_id?`, `work_date?` | `employee_id`, `assignment_no`, `branch_id`, `work_date`, `start_time`, `end_time`, `task` | R4,B04; không ghi. |
| `hr.save_assignment` `procedures/save_assignment.sql` | `assignment:json` | assignment đã lưu | R4,B02,B04; transaction có; chống chồng ca. |
| `analytics.dashboard` `queries/dashboard.sql` | `branch_id?`, `date_from?`, `date_to?` | `revenue`, `order_count`, `low_stock_count`, `top_product_name?` | R15; không ghi; **xác nhận** shape card. |
| `analytics.revenue` `queries/revenue.sql` | `branch_id?`, `date_from`, `date_to`, `group_by` | `period`, `branch_id?`, `sales_channel?`, `revenue` | R15; không ghi; chỉ đơn đã thanh toán. **Xác nhận** allowed `group_by`. |
| `analytics.top_products` `queries/top_products.sql` | `branch_id?`, `date_from?`, `date_to?` | `product_id`, `product_name`, `quantity_sold`, `merchandise_amount`, `rank?` | R15; không ghi; Window Function nếu xếp hạng. |
| `analytics.inventory_flow` `queries/inventory_flow.sql` | `branch_id?`, `date_from?`, `date_to?` | `ingredient_id`, `received`, `consumed`, `remaining`, `unit` | R15,B07,B13; không ghi; Sales chỉ cấp đơn hoàn tất. |

## Quyết định leader cần chốt trước khi triển khai

1. Mã sinh của chi nhánh, nhân viên, sản phẩm, nguyên liệu, phiếu nhập và đơn hàng do SQL hay người dùng nhập; cùng quy tắc update/upsert cho object JSON.
2. Tên cột JSON chính thức, miền status/kênh/phương thức thanh toán, `group_by`, và định dạng output lồng nhau hay phẳng cho chi tiết đơn/phiếu.
3. Contract database object dùng chung để Sales/Inventory gọi kiểm tra quyền và phân công HR.
4. Cách xử lý delete dòng cha còn topping, cập nhật kênh bán trong `sales.update_order`, và khóa/Isolation Level cho thanh toán.
5. Quy trình tạo `CHI_NHANH` cùng `NHAN_VIEN` phụ trách trong một transaction có FK deferred.
