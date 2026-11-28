# Cơ sở dữ liệu

Chạy `python scripts/migrate.py` với `DATABASE_URL`. Runner chạy migration theo thứ tự, lưu checksum trong `schema_migrations` và dừng khi migration đã áp dụng bị sửa. Ba migration foundation lịch sử không được chỉnh sửa vì checksum. SQL nghiệp vụ không chạy tự động; đặt trong `database/modules/` và chỉ đăng ký sau review.
