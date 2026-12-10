# Cơ sở dữ liệu

Chạy `python scripts/migrate.py` với `DATABASE_URL`. Runner chạy migration theo thứ tự, lưu checksum trong `schema_migrations` và dừng khi migration đã áp dụng bị sửa. Ba migration foundation lịch sử không được chỉnh sửa vì checksum.

Migration `004_install_business_objects.sql` cài object theo thứ tự HR & Analytics → Inventory → Sales, sau đó đồng bộ sequence và smoke-test ba hàm dùng chung. Trước khi cài, migration từ chối object trùng tên và mọi dòng bán lịch sử thiếu công thức; lỗi rollback toàn bộ migration. Ba file `database/modules/*/*_objects.sql` được giữ làm nguồn DDL đã review và test parity.

Migration `005_nonempty_identifiers.sql` khóa và kiểm tra tám cột mã định danh/mã quyền trước khi thêm CHECK cấm chuỗi rỗng hoặc toàn whitespace. Nếu dữ liệu cũ vi phạm, runner rollback, không sửa dữ liệu và không ghi history 005. Readiness kiểm tra checksum 005 cùng tám CHECK đúng bảng/biểu thức.

Migration `006_numeric_domain_validation.sql` thay thế đúng hai function `fn_hr_save_employee` và `fn_sales_update_order`. Salary từ JSON và giá trị giảm hiệu lực được kiểm tra trên numeric gốc trước khi PostgreSQL làm tròn về `numeric(14,2)`.

Migration `007_integrity_and_date_validation.sql` thực hiện preflight dưới khóa bảng rồi bổ sung 17 CHECK (2 CHECK giảm giá `don_hang`, 15 CHECK văn bản bắt buộc không rỗng/khoảng trắng) và `CREATE OR REPLACE` 7 function (`fn_hr_save_employee` dựa trên bản 006, `fn_hr_save_branch`, `fn_hr_save_assignment`, `fn_check_employee_permission`, `fn_hr_top_products`, `fn_hr_revenue`, `fn_calculate_inventory`). SQL trong `database/modules/*/*_objects.sql` và migration 004 là snapshot bất biến trước bản vá; definition runtime sau khi cài 007 nằm trong migration 007. Không chạy lại file snapshot để ghi đè bản vá.

Migration `008_sales_confirmation_integrity.sql` chỉ thay `fn_sales_confirm_order`:
khóa và kiểm mọi sản phẩm của đơn trước khi chốt giá. Definition runtime của hàm
này nằm ở 008; `fn_sales_update_order` ở 006, bảy hàm Phase 2 ở 007, các hàm
khác ở 004. Truy vấn `queries/receipt_detail.sql` tính thành tiền/tổng phiếu khi
đọc, không sửa view lịch sử hoặc lưu giá trị suy diễn.

Chỉ chạy 004–008 trên database thật khi có backup đã kiểm tra, quyền triển khai riêng và cửa sổ bảo trì không có tiến trình nghiệp vụ ghi dữ liệu. Khi preflight chặn, giữ nguyên database, đọc lỗi collision/dữ liệu, xử lý qua quyết định riêng rồi chạy lại runner; không DROP object, sửa dữ liệu hoặc bỏ qua preflight tại chỗ.
