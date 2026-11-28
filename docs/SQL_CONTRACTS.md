# Hợp đồng SQL

Nguồn đặc tả thực thi duy nhất là `app/db/registry.py`: mỗi trong 38 operation nghiệp vụ có `ParamSpec` (tên, kiểu, bắt buộc, nullable/default), loại operation, chủ sở hữu và đường dẫn file. Trang **Trạng thái SQL** đọc cùng metadata này để sinh form chung, nhờ đó frontend, API và contract không dùng tên tham số khác nhau. Cột kết quả, transaction contract, R/B và tiêu chí nghiệm thu theo từng operation nằm tại các file phân công trong `docs/tasks/`; thành viên phải bổ sung chúng trước khi chuyển operation từ `PENDING` sang `IMPLEMENTED`.

API thống nhất: `POST /api/operations/{operation_id}` nhận `{"params": {...}}`. GET chỉ dành cho query kỹ thuật được registry đánh dấu `allow_get`; không operation ghi nào được gọi bằng GET. Kết quả thành công là `{"operation": "...", "rows": [...]}`. `PENDING` trả 501, ID không tồn tại trả 404, sai method trả 405, file/object sai trả 500 và database không sẵn sàng trả 503. SQL dùng named parameter Psycopg; transaction `có` phải do module định nghĩa, kiểm thử và ghi rõ trong file.

| Operation | Module / phụ trách | R/B | File / kiểu | Input → Output | Nghiệm thu / transaction |
|---|---|---|---|---|---|
| `sales.list_orders`, `sales.order_detail` | Sales / Hoàng Hoài Nam | R6-R10, B06-B11 | `queries/*.sql` / query | branch/date/status, order_id → header, payment, line/topping rows | lọc đúng, không giả dữ liệu / không |
| `sales.create_draft`, `sales.add_line`, `sales.update_line`, `sales.delete_line`, `sales.update_order` | Sales | R6-R8, B02,B05-B09 | `procedures/*.sql` / procedure | mã đơn, nhân viên, món, topping, khách, giảm → order/line state | validate topping và giá chốt / có |
| `sales.confirm_order`, `sales.pay_order`, `sales.change_status` | Sales | R9-R10, B06,B10-B11 | `procedures/*.sql` / procedure | order_id, payment/status → state và tổng do SQL tính | idempotency, khóa thanh toán / có |
| `inventory.list_products`, `inventory.product_detail`, `inventory.list_ingredients` | Inventory / Lê Nguyễn Trung Kiên | R5,R11,R12, B05,B07,B13 | `queries/*.sql` / query | filters/id → danh mục, công thức, đơn vị | cột tên/mã/trạng thái/giá hoặc định lượng / không |
| `inventory.save_product`, `inventory.save_ingredient`, `inventory.save_recipe` | Inventory | R5,R11-R12 | `procedures/*.sql` / procedure | fields danh mục/công thức → object đã lưu | bảo toàn lịch sử / có khi cần |
| `inventory.list_suppliers`, `inventory.save_supplier`, `inventory.list_receipts`, `inventory.receipt_detail`, `inventory.create_receipt` | Inventory | R13-R14, B02,B05,B12 | query/procedure | filters/header+lines → NCC, phiếu, dòng nhập | phiếu có dòng và quyền nhận / có cho tạo phiếu |
| `inventory.list_stock`, `inventory.update_threshold`, `inventory.low_stock` | Inventory | R15, B05,B07,B13 | query/procedure | branch/ingredient/threshold → received, consumed, remaining, below_threshold | không lưu lượng tồn suy diễn / không, trừ cập nhật ngưỡng |
| `hr.list_branches`, `hr.save_branch`, `hr.list_employees`, `hr.employee_detail`, `hr.save_employee` | HR & Analytics / Lê Ngọc Hiển | R1-R3, B01-B03,B05 | query/procedure | filter hoặc branch/employee fields → object/cột nhân sự | người phụ trách/cấp trên hợp lệ / có khi ghi |
| `hr.management_tree`, `hr.list_permissions`, `hr.save_permissions`, `hr.list_assignments`, `hr.save_assignment` | HR & Analytics | R3-R4, B02-B04 | query/procedure | employee/branch/date/permissions → cây, quyền, ca | recursive CTE, không chu trình/chồng ca / có khi ghi |
| `analytics.dashboard`, `analytics.revenue`, `analytics.top_products`, `analytics.inventory_flow` | HR & Analytics | R15, B07,B13 | `queries/*.sql` / query/view | branch/date/grouping → metric, series, ranking, nhập-tiêu hao-tồn | chỉ dùng đơn đã thanh toán/hoàn tất theo contract / không |

Mỗi file SQL phải mở đầu bằng comment nêu operation ID, input, output, R/B, lỗi dự kiến và transaction contract; skeleton comment không được đăng ký `IMPLEMENTED`.
