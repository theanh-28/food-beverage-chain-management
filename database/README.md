# Cơ sở dữ liệu

Chạy `python scripts/migrate.py` với `DATABASE_URL`. Runner chạy migration theo thứ tự, lưu checksum trong `schema_migrations` và dừng khi migration đã áp dụng bị sửa. Ba migration foundation lịch sử không được chỉnh sửa vì checksum.

Migration `004_install_business_objects.sql` cài object theo thứ tự HR & Analytics → Inventory → Sales, sau đó đồng bộ sequence và smoke-test ba hàm dùng chung. Trước khi cài, migration từ chối object trùng tên và mọi dòng bán lịch sử thiếu công thức; lỗi rollback toàn bộ migration. Ba file `database/modules/*/*_objects.sql` được giữ làm nguồn DDL đã review và test parity.

Migration `005_nonempty_identifiers.sql` khóa và kiểm tra tám cột mã định danh/mã quyền trước khi thêm CHECK cấm chuỗi rỗng hoặc toàn whitespace. Nếu dữ liệu cũ vi phạm, runner rollback, không sửa dữ liệu và không ghi history 005. Readiness kiểm tra checksum 005 cùng tám CHECK đúng bảng/biểu thức.

Chỉ chạy 004–005 trên database thật khi có backup đã kiểm tra, quyền triển khai riêng và cửa sổ bảo trì không có tiến trình nghiệp vụ ghi dữ liệu. Khi preflight chặn, giữ nguyên database, đọc lỗi collision/dữ liệu, xử lý qua quyết định riêng rồi chạy lại runner; không DROP object, sửa dữ liệu hoặc bỏ qua preflight tại chỗ.
