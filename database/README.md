# Cơ sở dữ liệu

Chạy `python scripts/migrate.py` với `DATABASE_URL`. Runner chạy migration theo thứ tự, lưu checksum trong `schema_migrations` và dừng khi migration đã áp dụng bị sửa. Ba migration foundation lịch sử không được chỉnh sửa vì checksum.

Migration `004_install_business_objects.sql` cài object theo thứ tự HR & Analytics → Inventory → Sales, sau đó đồng bộ sequence và smoke-test ba hàm dùng chung. Trước khi cài, migration từ chối object trùng tên và mọi dòng bán lịch sử thiếu công thức; lỗi rollback toàn bộ migration. Ba file `database/modules/*/*_objects.sql` được giữ làm nguồn DDL đã review và test parity.

Migration `005_nonempty_identifiers.sql` khóa và kiểm tra tám cột mã định danh/mã quyền trước khi thêm CHECK cấm chuỗi rỗng hoặc toàn whitespace. Nếu dữ liệu cũ vi phạm, runner rollback, không sửa dữ liệu và không ghi history 005. Readiness kiểm tra checksum 005 cùng tám CHECK đúng bảng/biểu thức.

Migration `006_numeric_domain_validation.sql` thay thế đúng hai function `fn_hr_save_employee` và `fn_sales_update_order`. Salary từ JSON và giá trị giảm hiệu lực được kiểm tra trên numeric gốc trước khi PostgreSQL làm tròn về `numeric(14,2)`. Đây là bản vá DB-02 đang chờ review, chưa được phê duyệt triển khai trên database chính/demo. SQL trong `database/modules/*/*_objects.sql` và migration 004 là snapshot bất biến của definition trước bản vá; definition runtime sau khi cài 006 nằm trong migration 006. Không chạy lại file snapshot để ghi đè bản vá.

Chỉ chạy 004–006 trên database thật khi có backup đã kiểm tra, quyền triển khai riêng và cửa sổ bảo trì không có tiến trình nghiệp vụ ghi dữ liệu. Khi preflight chặn, giữ nguyên database, đọc lỗi collision/dữ liệu, xử lý qua quyết định riêng rồi chạy lại runner; không DROP object, sửa dữ liệu hoặc bỏ qua preflight tại chỗ.
