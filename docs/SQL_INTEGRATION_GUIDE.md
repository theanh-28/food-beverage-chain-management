# Hướng dẫn tích hợp SQL

1. Viết file trong đúng `database/modules/<module>/{queries,views,functions,procedures,triggers,tests}/`; đặt tên theo operation ID, dùng tham số Psycopg dạng `%(branch_id)s`, tuyệt đối không nối chuỗi input.
2. Bổ sung contract trong `docs/SQL_CONTRACTS.md`, test SQL và đăng ký một `Operation` tại `app/db/registry.py`. Chỉ đổi `PENDING` thành `IMPLEMENTED` khi file, contract và test đã review.
3. Frontend gọi `POST /api/operations/{operation_id}` với body `{ "params": { ... } }`. API kiểm tra registry trước khi đọc file; PENDING trả 501, ID lạ trả 404, lỗi cấu hình trả 500 và lỗi database trả 503.
4. Migration nghiệp vụ đặt tại `database/migrations/NNN_mo_ta.sql`, số lớn hơn migration hiện có, có review schema dependency. Runner chạy theo tên, lưu checksum và dừng/rollback nếu migration lỗi hoặc file đã áp dụng bị sửa. Không đặt SQL nghiệp vụ chưa hoàn chỉnh trong migration tự động.
5. Procedure/transaction nghiệp vụ phải mô tả rõ transaction contract trong SQL contract. Executor chỉ cung cấp transaction kỹ thuật cho một operation, không tự chia nhỏ quy trình nghiệp vụ.

Chạy trực tiếp bằng `psql "$env:DATABASE_URL" -f <file.sql>` và chạy API/test bằng `python -m pytest -q`. Quan hệ phụ thuộc: Sales và Inventory dùng quyền/phân công của HR; Inventory đọc đơn hoàn tất từ Sales; Analytics đọc tổng tiền do Sales cung cấp.
