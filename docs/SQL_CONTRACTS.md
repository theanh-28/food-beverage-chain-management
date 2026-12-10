# Hợp đồng tích hợp SQL

`app/db/registry.py` là nguồn tên operation, file SQL và kiểu tham số có hiệu lực. SQL nghiệp vụ đã được cài bởi migration 004, nghiệm thu qua backend và 38 operation runtime đã `IMPLEMENTED` tại M3B.

> M3B: 38 operation runtime đã `IMPLEMENTED`. Mọi PostgreSQL `numeric`/`decimal` trong response nghiệp vụ, kể cả JSON/JSONB lồng nhau, là JSON string chính xác; integer, boolean, null, mã và ngày giờ giữ nguyên kiểu/quy ước.

`/ready` chỉ sẵn sàng khi đủ 13 bảng, history/checksum migration 004–006, 43 object nghiệp vụ và 8 CHECK B01 đúng bảng, biểu thức, trạng thái validated trong schema đích. Migration 006 chỉ kiểm tra miền numeric trước coercion: salary âm rất nhỏ và tỷ lệ phần trăm lớn hơn 100 trên giá trị giảm hiệu lực bị từ chối trước khi ghi; `KHONG_GIAM` với giá trị khác 0 cũng bị từ chối trước rounding. Chữ ký, schema trả về và quy tắc làm tròn tiền giữ nguyên. Definition runtime của hai function sau khi cài 006 nằm trong migration 006; các file module và migration 004 là snapshot cũ.

## Quy ước chung

- API: `POST /api/operations/{operation_id}`, body `{"params": {...}}`. Backend chuyển `decimal` thành `Decimal`, `date`/`time`/`timestamp` thành kiểu Python tương ứng và object/list thành `Jsonb`.
- Kiểu: `string`, `integer`, `decimal`, `boolean`, `date` (`YYYY-MM-DD`), `time` (`HH:MM[:SS]`), `timestamp` (ISO-8601), `json` (object), `lines` (mảng object). Chuỗi mã và SĐT luôn giữ dạng `string`.
- Tham số cấp cao nhất không bắt buộc hiện được Registry materialize thành `NULL`; backend hiện **không phân biệt** client bỏ hẳn tham số với client gửi `null`. Vì vậy chỉ object JSON có semantics Partial Update bên dưới mới phân biệt được thuộc tính không gửi và `NULL`.
- Đầu ra query là nhiều dòng; procedure trả một dòng trạng thái hoặc object đã ghi. `sales.order_detail` và `inventory.receipt_detail` trả **một dòng header** với cột `lines:json` là danh sách dòng; không trả header lặp lại theo từng dòng.
- DDL tạo View, Function, Procedure, Trigger, Index phải ở migration mới đã review. File operation runtime chỉ gọi/query object đã cài. Executor mở transaction kỹ thuật và commit/rollback một lần; procedure không tự `COMMIT`/`ROLLBACK` trái contract.

## Cấu trúc JSON dùng chung

| Object | Trường contract tối thiểu | Ý nghĩa / nullable |
|---|---|---|
| `customer` | `name:string?`, `phone:string?`, `delivery_address:string?` | NULL được phép trừ `GIAO_HANG`, khi đó cả ba bắt buộc theo B09. |
| `product` | `product_id:string`, `name:string`, `size:string`, `type:DO_UONG\|DO_AN_VAT\|TOPPING`, `description:string?`, `status:DANG_BAN\|NGUNG_BAN`, `price:decimal` | Mã `SP...` do người dùng nhập khi tạo; khi cập nhật `product_id` bắt buộc, trường không gửi giữ nguyên theo procedure đã chốt. |
| `ingredient` | `ingredient_id:string`, `name:string`, `unit:string`, `storage:string?`, `status:DANG_DUNG\|NGUNG_DUNG` | Mã `NL...` do người dùng nhập; `storage` có thể NULL. |
| `supplier` | `supplier_id:string`, `name:string`, `phone:string`, `email:string?`, `address:string`, `status:HOP_TAC\|NGUNG_HOP_TAC` | Mã `NCC...` do người dùng nhập; chỉ email nullable theo DDL. |
| `branch` | `branch_id:string`, `name:string`, `address:string`, `phone:string`, `opened_on:date`, `status:HOAT_DONG\|NGUNG_HOAT_DONG`, `manager:employee` | Mã `CN...` do người dùng nhập; `manager` là object employee đầy đủ khi khởi tạo vòng FK. |
| `employee` | `employee_id:string`, `name:string`, `phone:string`, `email:string`, `start_date:date`, `status:DANG_LAM\|NGUNG_LAM`, `role:string`, `salary:decimal`, `branch_id:string`, `manager_id:string?` | Mã `NV...` do người dùng nhập; `manager_id=NULL` nghĩa không có cấp trên. |
| `receipt` | `supplier_id:string`, `branch_id:string`, `employee_id:string`, `received_at:timestamp`, `note:string?` | `receipt_id` không nhận từ client: SQL sinh `so_phieu`; NULL note hợp lệ. |
| `permissions` | từng object `{permission:string}` | `lines` thay toàn bộ tập quyền trong transaction; mảng rỗng nghĩa thu hồi toàn bộ quyền. |
| `lines` công thức | từng object: `ingredient_id:string`, `quantity:decimal` | thay toàn bộ công thức; không rỗng, quantity > 0. |
| `lines` phiếu nhập | từng object: `ingredient_id:string`, `quantity:decimal`, `unit_price:decimal` | không rỗng, ingredient không lặp, quantity > 0, unit_price >= 0. |
| `assignment` | `employee_id:string`, `branch_id:string`, `work_date:date`, `start_time:time`, `end_time:time`, `task:string` | SQL sinh `assignment_no`; khi cập nhật phải dùng khóa `(employee_id, assignment_no)` trong object đã chốt. |

### Partial Update trong object JSON

Áp dụng cho object `product`, `ingredient`, `supplier`, `branch`, `employee`, `assignment` đã tồn tại: thuộc tính **không có trong object** giữ giá trị hiện tại; thuộc tính có giá trị `null` xóa giá trị nếu cột DDL cho phép NULL; `null` cho cột NOT NULL bị từ chối; thuộc tính không thuộc contract bị từ chối; Primary Key không thay đổi. Quy tắc này không áp dụng cho `receipt`, `customer`, `lines` hoặc tham số top-level bị Registry mặc định `NULL`.

## Miền giá trị foundation đã chốt

`trang_thai_cn`: `HOAT_DONG`, `NGUNG_HOAT_DONG`; `trang_thai_nv`: `DANG_LAM`, `NGUNG_LAM`; `trang_thai_ncc`: `HOP_TAC`, `NGUNG_HOP_TAC`; `trang_thai_nl`: `DANG_DUNG`, `NGUNG_DUNG`; `loai_sp`: `DO_UONG`, `DO_AN_VAT`, `TOPPING`; `trang_thai_sp`: `DANG_BAN`, `NGUNG_BAN`; `kenh_ban`: `TAI_CHO`, `MANG_DI`, `GIAO_HANG`; `trang_thai_don`: `NHAP`, `DA_XAC_NHAN`, `DANG_CHE_BIEN`, `HOAN_TAT`, `HUY`; `loai_giam`: `KHONG_GIAM`, `PHAN_TRAM`, `SO_TIEN`; `trang_thai_tt`: `CHUA_THANH_TOAN`, `DA_THANH_TOAN`.

Giá bán, lương, đơn giá và ngưỡng không âm; số phục vụ/số phân công/số dòng/số lượng/định lượng dương; giờ kết thúc lớn hơn giờ bắt đầu. Cột tiền lưu trữ `numeric(14,2)` có giới hạn 999999999999.99; `discount_value` phải nằm trong miền cột trước khi ghi. Tổng tiền suy diễn (tiền hàng/giảm thực tế/phải trả) dùng `numeric` không giới hạn precision để tổng nhiều dòng hợp lệ không bị tràn chỉ vì tổng vượt precision của một cột đơn giá. Tham số Registry kiểu `integer` được API giới hạn trong miền PostgreSQL int4 trước khi gọi Executor. `email_nv` **không** còn UNIQUE theo migration 003. Các mã người dùng nhập theo tiền tố `CN`, `NV`, `SP`, `NL`, `NCC`; DDL không kiểm prefix, procedure chỉ xác thực nếu leader yêu cầu.

Migration 005 đã thêm CHECK B01: mã gốc và mã quyền phải có ít nhất một ký tự không phải whitespace, kể cả khi ghi SQL trực tiếp. Không có quy tắc tiền tố/định dạng mới. Phần trăm giảm giá (B08) tính `round(merchandise_amount * discount_value / 100, 2)` trong `fn_calculate_order_totals`: tiền giảm được làm tròn đến **hai chữ số thập phân** theo quyết định đã duyệt; thuật toán không đổi.

## Sales - Hoàng Hoài Nam

| Operation / file | Input | Output tối thiểu | R/B, transaction, nghiệm thu |
|---|---|---|---|
| `sales.list_orders` `queries/list_orders.sql` | `branch_id?`, `date_from?`, `date_to?`, `status?` | `order_id`, `created_at`, `service_no`, `branch_id`, `employee_id`, `sales_channel`, `order_status`, `payment_status` | R6,R9,R15; lọc NULL đúng, không ghi. |
| `sales.order_detail` `queries/order_detail.sql` | `order_id` | `order_id`, branch/employee/channel/status, `customer:json`, discount/payment fields, `merchandise_amount`, `actual_discount`, `amount_due`, `lines:json[]` (`line_no`, `product_id`, `product_name`, `quantity`, `unit_price`, `parent_line`, `note`) | R6-R10,B06-B11; không ghi; topping phải cùng đơn. |
| `sales.create_draft` `procedures/create_draft.sql` | `branch_id`, `employee_id`, `sales_channel`, `customer?` | `order_id`, `service_no`, `order_status`, `created_at` | R6,B02,B09; transaction có; SQL sinh mã đơn/số phục vụ theo branch-ngày và chống xung đột đồng thời. |
| `sales.add_line` `procedures/add_line.sql` | `order_id`, `product_id`, `quantity`, `parent_line?`, `note?` | `order_id`, `line_no`, `product_id`, `quantity`, `parent_line`, `order_status` | R7,B06,B11; transaction có; test topping sai cha, đồ uống số lượng khác 1. |
| `sales.update_line` `procedures/update_line.sql` | `order_id`, `line_no`, `quantity?`, `note?` | `order_id`, `line_no`, `product_id`, `quantity`, `parent_line`, `order_status` | R7,B06,B11; transaction có; đọc lại note/lines/tổng tiền qua `sales.order_detail`. |
| `sales.delete_line` `procedures/delete_line.sql` | `order_id`, `line_no` | `order_id`, `line_no`, `deleted:boolean` | R7,B11; transaction có; từ chối xóa dòng đồ uống còn topping, phải xóa topping trước. |
| `sales.update_order` `procedures/update_order.sql` | `order_id`, `sales_channel?`, `discount_type?`, `discount_value?`, `customer?` | `order_id`, `sales_channel`, `discount_type`, `discount_value`, `actual_discount`, `amount_due` | R6,R8,R10,B08-B11; transaction có; chỉ đổi kênh khi `NHAP`, sau đó áp dụng B09. |
| `sales.confirm_order` `procedures/confirm_order.sql` | `order_id`, `employee_id` | `order_id`, `order_status`, `confirmed_at?`, `merchandise_amount`, `actual_discount`, `amount_due` | R7,R9,R10,B02,B06,B11; transaction có; migration 008 kiểm lại và khóa mọi sản phẩm `DANG_BAN` (kể cả topping) đến commit rồi mới chốt giá. Đơn đã xác nhận không bị hồi tố. |
| `sales.pay_order` `procedures/pay_order.sql` | `order_id`, `payment_method`, `reference?` | `order_id`, `payment_status`, `paid_at`, `amount_due` | R9-R10,B10-B11; transaction/locking có: khóa đúng đơn, kiểm `DA_XAC_NHAN` và chưa thanh toán; chỉ `TIEN_MAT`/`CHUYEN_KHOAN`, reference theo D2-01. |
| `sales.change_status` `procedures/change_status.sql` | `order_id`, `status`, `employee_id` | `order_id`, `order_status`, `payment_status` | R9,B02,B10-B11; transaction có; chỉ hủy `NHAP`/`DA_XAC_NHAN` chưa thanh toán; chuyển chế biến/hoàn tất phải đã thanh toán (D2-02). |

## Inventory - Lê Nguyễn Trung Kiên

| Operation / file | Input | Output tối thiểu | R/B, transaction, nghiệm thu |
|---|---|---|---|
| `inventory.list_products` `queries/list_products.sql` | `status?` | `product_id`, `name`, `size`, `type`, `price`, `status` | R5,B05; không ghi; dùng miền `DANG_BAN`/`NGUNG_BAN`. |
| `inventory.product_detail` `queries/product_detail.sql` | `product_id` | product fields, `ingredient_id`, `quantity`, `unit` | R5,R12,B07; không ghi; hiển thị cả công thức. |
| `inventory.save_product` `procedures/save_product.sql` | `product:json` | product đã lưu | R5,B05,B11,B13; transaction có; không hồi tố sản phẩm đã dùng. |
| `inventory.list_ingredients` `queries/list_ingredients.sql` | `status?` | `ingredient_id`, `name`, `unit`, `storage`, `status` | R11; không ghi. |
| `inventory.save_ingredient` `procedures/save_ingredient.sql` | `ingredient:json` | ingredient đã lưu | R11,B11-B13; transaction có; không đổi đơn vị khi đã phát sinh. |
| `inventory.save_recipe` `procedures/save_recipe.sql` | `product_id`, `lines:lines` | `product_id`, `line_count`, `updated:boolean` | R12,B05,B07,B13; transaction có; tối thiểu một nguyên liệu, định lượng dương. |
| `inventory.list_suppliers` `queries/list_suppliers.sql` | `status?` | `supplier_id`, `name`, `phone`, `email`, `address`, `status` | R13; không ghi. |
| `inventory.save_supplier` `procedures/save_supplier.sql` | `supplier:json` | supplier đã lưu | R13,B11; transaction có; chỉ ngừng dùng khi đã phát sinh. |
| `inventory.list_receipts` `queries/list_receipts.sql` | `branch_id?`, `date_from?`, `date_to?` | `receipt_id`, `received_at`, `supplier_id`, `branch_id`, `employee_id`, `note` | R13,B02; không ghi. |
| `inventory.receipt_detail` `queries/receipt_detail.sql` | `receipt_id` | `receipt_id`, `received_at`, `supplier_id`, `branch_id`, `employee_id`, `note`, `lines:json[]` (`ingredient_id`, `ingredient_name`, `unit`, `quantity`, `unit_price`, `line_amount`), `total_amount` | R13-R14,B12; không ghi. `line_amount` và `total_amount` là tích/tổng `numeric` suy diễn, giữ tối đa 5 chữ số thập phân; API trả chuỗi thập phân chính xác. Phiếu rỗng trả `lines=[]`, `total_amount="0"`; mã không tồn tại trả 0 dòng. |
| `inventory.create_receipt` `procedures/create_receipt.sql` | `receipt:json`, `lines:lines` | `receipt_id`, `received_at`, `line_count`, `lines:json` | R13-R14,B02,B05,B12; transaction có; SQL sinh mã phiếu, HR quyền/phân công và ít nhất một dòng. |
| `inventory.list_stock` `queries/list_stock.sql` | `branch_id?` | `branch_id`, `ingredient_id`, `unit`, `quantity_received`, `quantity_consumed`, `quantity_remaining`, `minimum_threshold`, `below_threshold` | R15,B07,B13; không ghi/lưu tồn suy diễn. |
| `inventory.update_threshold` `procedures/update_threshold.sql` | `branch_id`, `ingredient_id`, `minimum_threshold` | cặp tồn và ngưỡng mới | R15,B05; transaction có; ngưỡng không âm. |
| `inventory.low_stock` `queries/low_stock.sql` | `branch_id?` | cùng cột `list_stock`, chỉ dòng dưới ngưỡng | R15,B13; không ghi. |

## HR & Analytics - Lê Ngọc Hiển

| Operation / file | Input | Output tối thiểu | R/B, transaction, nghiệm thu |
|---|---|---|---|
| `hr.list_branches` `queries/list_branches.sql` | `status?` | `branch_id`, `name`, `address`, `phone`, `opened_on`, `status`, `manager_id` | R1; không ghi. |
| `hr.save_branch` `procedures/save_branch.sql` | `branch:json` có `manager:employee` khi tạo mới | `branch_id`, `manager_id`, branch đã lưu | R1,B02; một procedure/transaction duy nhất tạo cả branch và manager để FK deferred kiểm tại commit. Không dùng hai HTTP request độc lập. |
| `hr.list_employees` `queries/list_employees.sql` | `branch_id?` | `employee_id`, `name`, `phone`, `email`, `branch_id`, `manager_id`, `role`, `salary`, `status` | R2-R3; không ghi. |
| `hr.employee_detail` `queries/employee_detail.sql` | `employee_id` | employee, cấp trên, branch, permissions | R2-R3; không ghi. |
| `hr.save_employee` `procedures/save_employee.sql` | `employee:json` | employee đã lưu | R2-R3,B02-B05; transaction có; không self/cycle. |
| `hr.management_tree` `queries/management_tree.sql` | `employee_id?` | `employee_id`, `manager_id`, `depth`, `path:text[]` | R3,B03; Recursive CTE; không ghi. |
| `hr.list_permissions` `queries/list_permissions.sql` | `employee_id` | `employee_id`, `permission` | R2,B02; không ghi. |
| `hr.save_permissions` `procedures/save_permissions.sql` | `employee_id`, `permissions:lines` (`{permission:string}`) | `employee_id`, `permission_count` | R2,B02; transaction có; mảng rỗng thu hồi toàn bộ quyền. |
| `hr.list_assignments` `queries/list_assignments.sql` | `employee_id?`, `branch_id?`, `work_date?` | `employee_id`, `assignment_no`, `branch_id`, `work_date`, `start_time`, `end_time`, `task` | R4,B04; không ghi. |
| `hr.save_assignment` `procedures/save_assignment.sql` | `assignment:json` | assignment đã lưu | R4,B02,B04; transaction có; chống chồng ca. |
| `analytics.dashboard` `queries/dashboard.sql` | `branch_id?`, `date_from?`, `date_to?` | `revenue`, `order_count`, `low_stock_count`, `top_product_id?`, `top_product_name?` | R15; không ghi. |
| `analytics.revenue` `queries/revenue.sql` | `branch_id?`, `date_from`, `date_to`, `group_by` | `period?`, `branch_id?`, `sales_channel?`, `revenue` | R15; không ghi; `group_by` chỉ `day`, `branch`, `sales_channel`; chỉ đơn đã thanh toán. |
| `analytics.top_products` `queries/top_products.sql` | `branch_id?`, `date_from?`, `date_to?` | `product_id`, `product_name`, `quantity_sold`, `merchandise_amount`, `rank?` | R15; không ghi; Window Function nếu xếp hạng. |
| `analytics.inventory_flow` `queries/inventory_flow.sql` | `branch_id?`, `date_from?`, `date_to?` | `ingredient_id`, `received`, `consumed`, `remaining`, `unit` | R15,B07,B13; không ghi; Sales chỉ cấp đơn hoàn tất. |

## Quy ước database object và quyết định đã chốt

### Quy ước triển khai HR & Analytics

- Các object ghi dùng tên trường như output của operation. Khi sửa, trường không gửi giữ dữ liệu cũ. `hr.save_branch` nhận đầy đủ hồ sơ nhân viên mới lúc tạo và chỉ nhận `manager: {"employee_id":"..."}` lúc thay người phụ trách. Khi tạo phân công, bỏ `assignment_no` để SQL cấp số tiếp theo của nhân viên. Khi sửa, gửi cả `employee_id` và `assignment_no`.
- `hr.management_tree.path` là mảng mã nhân viên (`text[]`), bắt đầu từ gốc đang xem với `depth=0`. Khi bỏ `employee_id`, trả cây của tất cả nhân viên gốc.
- Hàm kiểm quyền nhận thời điểm dạng `timestamptz`, đổi sang giờ Việt Nam và xét ca theo khoảng đóng ở đầu, mở ở cuối. `reason_code` là NULL khi `allowed=true`.
- Doanh thu và sản phẩm bán chạy lấy đơn đã thanh toán theo ngày thanh toán tại Việt Nam. Khoảng ngày gồm cả hai đầu. `analytics.inventory_flow` cộng dữ liệu do Inventory trả theo nguyên liệu khi không lọc chi nhánh.
- HR, Sales và Inventory dùng mã quyền `SELL` cho bán hàng và `NHAP_HANG` cho nhập hàng. Mã phân biệt hoa thường và không có khoảng trắng ở hai đầu.

### Quy ước triển khai Inventory

- Phiếu nhập mới yêu cầu nhà cung cấp `HOP_TAC` và mọi nguyên liệu `DANG_DUNG`; từ chối toàn bộ phiếu nếu một điều kiện sai. Trạng thái mới chỉ áp dụng cho giao dịch mới, lịch sử phiếu và công thức vẫn tra cứu được.
- Inventory và dashboard HR dùng ngưỡng mặc định 0 cho cặp chi nhánh–nguyên liệu chưa có dòng `TON`. Chỉ cảnh báo khi tồn cuối kỳ nhỏ hơn ngưỡng; tồn bằng ngưỡng không cảnh báo. Quy tắc này không tạo dòng ngưỡng và không chặn bán.
- `inventory.save_recipe` thay toàn bộ danh sách nguyên liệu trong một transaction khi sản phẩm chưa có dòng bán. Nếu một dòng lỗi, công thức cũ được giữ nguyên. Sau dòng bán đầu tiên, dùng mã sản phẩm mới khi cần đổi công thức để bảo toàn lịch sử.
- Danh mục `san_pham` có thể được tạo trước khi có công thức. `trg_inventory_require_recipe` trên `dong_don` chặn thêm dòng bán hoặc đổi sản phẩm dòng bán sang mã chưa có công thức. Đây là thời điểm bắt buộc công thức theo R12.
- Thành tiền dòng nhập (`so_luong_nhap * don_gia_nhap`) và tổng giá trị phiếu là phép tính đọc, không lưu cột suy diễn. Truy vấn SQL minh họa ở `DATABASE_SPEC.md` (R14).
- Tiêu hao tính cho đơn hiện ở trạng thái `HOAN_TAT`, gồm món chính và topping, phân kỳ theo ngày tạo đơn tại Việt Nam. Báo cáo tái tính theo trạng thái hiện tại, không phải snapshot chốt sổ bất biến.
- MVP không giữ kho, không đặt trước và không tự động chặn bán theo tồn.

### Object database dùng chung

| Chủ sở hữu | Chữ ký/đầu vào | Đầu ra và trách nhiệm |
|---|---|---|
| HR | `fn_check_employee_permission(employee_id:string, permission:string, branch_id:string, occurred_at:timestamp)` | Trả `allowed:boolean`, `reason_code:string?`; kiểm quyền/phân công bao phủ. `reason_code`: `EMPLOYEE_NOT_FOUND`, `EMPLOYEE_INACTIVE`, `BRANCH_NOT_FOUND`, `BRANCH_INACTIVE`, `EMPLOYEE_NOT_STARTED`, `BRANCH_NOT_OPENED`, `PERMISSION_DENIED`, `NO_ACTIVE_ASSIGNMENT`. |
| Sales | `fn_calculate_order_totals(order_id:string)` | Trả `merchandise_amount:decimal`, `actual_discount:decimal`, `amount_due:decimal`, `payment_status:string`, `order_status:string`; nguồn duy nhất cho thanh toán/Analytics. |
| Inventory | `fn_calculate_inventory(branch_id:string?, date_from:date?, date_to:date?)` | Trả `branch_id`, `ingredient_id`, `received:decimal`, `consumed:decimal`, `remaining:decimal`, `unit`; nguồn duy nhất cho cảnh báo/Analytics. |

Tiền tố: `fn_` Function, `sp_` Stored Procedure, `vw_` View, `trg_` Trigger, `idx_` Index, `uq_` Unique Index/constraint, `seq_` Sequence. Leader review migration DDL trước khi module khác tham chiếu. Executor chỉ gọi operation runtime, không lặp DDL object trong operation file.

### Đồng thời và người phụ trách chi nhánh

`sales.pay_order` dùng isolation `READ COMMITTED` và row-level locking trên `don_hang`; mọi thao tác thay đổi cùng đơn phải lấy khóa theo cùng quy ước trước khi đọc/ghi trạng thái. Kiểm thử thanh toán trùng bằng hai kết nối độc lập. `sales.create_draft` dùng transaction-scoped advisory lock theo `(branch_id, ngày Asia/Ho_Chi_Minh)` để cấp số phục vụ; timestamp tạo đơn và kiểm quyền HR được lấy sau khi lấy lock. Nếu phải chờ qua nửa đêm, function xác định lại ngày Việt Nam và lấy lock của ngày mới trước khi cấp số. Kiểm thử cạnh tranh cấp số bằng hai kết nối độc lập trong cùng chi nhánh/ngày. `sales.confirm_order`, `sales.pay_order` và `sales.change_status` lấy timestamp nghiệp vụ ngay sau khi lấy row lock trên đơn; HR permission (với operation có kiểm quyền) và thời điểm ghi nhận dùng cùng timestamp. Test dùng hai kết nối, giữ row lock rồi xác nhận timestamp/HR audit sau khi nhả khóa.

Khi đổi người phụ trách, nhân viên mới phải thuộc đúng chi nhánh, có `DANG_LAM` và chưa phụ trách chi nhánh khác. Không chuyển chi nhánh hoặc xóa nhân viên phụ trách nếu chưa có người thay thế. Quy tắc này hiện là SQL nghiệp vụ HR theo R1/B02, không thay đổi DDL foundation.

### Quy ước migration

Migration `004_install_business_objects.sql` cài HR & Analytics → Inventory → Sales trong một transaction do runner quản lý. Preflight từ chối object trùng tên trong schema đích và mọi dòng bán lịch sử thiếu công thức. Sau cài đặt, migration khởi tạo `seq_sales_order_id` và `seq_inventory_receipt` từ hậu tố hợp lệ lớn nhất cộng một bằng `ALTER SEQUENCE ... RESTART WITH`, rồi smoke-test toàn bộ object và ba hàm dùng chung mà không ghi dữ liệu. Không sửa migration đã áp dụng.

Migration `005_nonempty_identifiers.sql` khóa tám bảng liên quan, kiểm tra mã hiện hữu không rỗng/toàn whitespace rồi thêm tám CHECK trong transaction của runner. Nếu có mã vi phạm, không tạo constraint hoặc history 005; dữ liệu cũ giữ nguyên. Readiness yêu cầu checksum 005 và đúng tám constraint đã được validate.

Triển khai database thật yêu cầu backup đã kiểm tra và cửa sổ bảo trì không có tiến trình nghiệp vụ ghi dữ liệu. Preflight bị chặn phải được xử lý ngoài migration theo quyết định riêng; không DROP object, sửa dữ liệu lịch sử hoặc bỏ qua kiểm tra để ép migration chạy.

### Quyết định Sales đã được leader phê duyệt

Các quyết định dưới đây đã được leader xác nhận trong PR #9; đây là quyết định nghiệp vụ, không đồng nghĩa DDL đã được cấp migration hoặc PR đã được nghiệm thu/merge.

1. **D2-01 – Phương thức thanh toán:** chỉ nhận chính xác `TIEN_MAT` và `CHUYEN_KHOAN` (phân biệt hoa thường, không chấp nhận khoảng trắng đầu/cuối). `TIEN_MAT` cho phép `reference=NULL`; nếu có reference thì phải không rỗng/không chỉ whitespace và tối đa 100 ký tự. `CHUYEN_KHOAN` bắt buộc reference không chỉ whitespace, tối đa 100 ký tự. Không tích hợp cổng/ngân hàng.
2. **D2-02 – Hủy đơn:** chỉ hủy `NHAP` hoặc `DA_XAC_NHAN` khi `CHUA_THANH_TOAN`. Không hủy đơn đã thanh toán, đang chế biến, hoàn tất hoặc đã hủy. Vẫn kiểm quyền `SELL` và khóa dòng đơn.
3. **D2-03 – Phạm vi MVP:** mỗi đơn chỉ có một lần thanh toán thành công và một phương thức; chống thanh toán trùng. Split payment và refund toàn phần/một phần được DEFERRED, không thay đổi schema trong PR này.

### Quyết định chung đã được leader phê duyệt

Các quy ước HR/Analytics và Inventory nêu trên đã được leader phê duyệt tại [biên bản quyết định chung ngày 02/12/2026](https://github.com/theanh-28/food-beverage-chain-management/pull/9#issuecomment-7345682516). Phê duyệt này chốt contract MVP nhưng không cấp số migration, không duyệt DDL migration và không bật Registry runtime.

### Findings M3A đã giải quyết tại M3B

- Decimal được trả bằng JSON string chính xác, không đi qua float. Frontend M4 không ép chuỗi decimal qua JavaScript Number nếu cần độ chính xác.
- `/ready` phân biệt foundation 001–003 với business schema 001–004 và từ chối checksum/object không hoàn chỉnh.
- `sales.update_line` trả `order_id`, `line_no`, `product_id`, `quantity`, `parent_line`, `order_status`; client gọi `sales.order_detail` sau mutation để đọc note, lines và tổng tiền chính thức.

### Quy ước Phase 2 (Migration 007 và API boundary)

- **Khoảng ngày đảo ngược (`date_from > date_to`):**
  - Ở lớp **API (`app/api/operations.py`)**: 6 operation `analytics.dashboard`, `analytics.revenue`, `analytics.top_products`, `analytics.inventory_flow`, `sales.list_orders`, `inventory.list_receipts` trả HTTP `422` (`code = INVALID_PARAMETERS`, `message = "Ngày bắt đầu không được sau ngày kết thúc"`, `fields = ["date_from", "date_to"]`).
  - Ở lớp **SQL (`007_integrity_and_date_validation.sql`)**: `fn_hr_revenue`, `fn_hr_top_products` và `fn_calculate_inventory` (cũng bảo vệ `analytics.dashboard`) từ chối `date_from > date_to` bằng `RAISE EXCEPTION`, kể cả khi database không có phát sinh. `sales.list_orders` và `inventory.list_receipts` giữ nguyên plain SQL query và được kiểm tra tại biên API.
- **Mốc ngày HR (B02/B04):** `fn_hr_save_assignment` yêu cầu `work_date >= employee.start_date` và `work_date >= assigned_branch.opened_on` trên bản ghi hiệu lực. `fn_hr_save_employee` và `fn_hr_save_branch` từ chối đổi `ngay_vao_lam` / `ngay_khai_truong` làm vô hiệu dữ liệu `phan_cong`, `don_hang` hoặc `phieu_nhap` hiện hữu (theo ngày `Asia/Ho_Chi_Minh`).
