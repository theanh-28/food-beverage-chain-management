# Bàn giao nền tảng MVP

Trạng thái bàn giao: **M2_BUSINESS_MIGRATION_VERIFIED** và **SQL_PENDING**. Không phải `PROJECT_COMPLETED`.

## Điều tra checksum 003

Git blob dùng LF có SHA-256 `adfa9d39263619c259e5ac3aca9cd0f651eb841a5eca86a2bff5137c6f99aae2`, trùng checksum PostgreSQL. `core.autocrlf=true` từng làm working tree thành CRLF (`c894…`). `.gitattributes` cố định LF cho migration; khôi phục raw Git blob cho 003 làm byte, image Docker và PostgreSQL khớp lại. Volume cũ được giữ nguyên; migration chạy lại thành công.

## Kết quả

Nền tảng gồm DDL PostgreSQL 17 cho 13 bảng, migration/checksum, FastAPI/Psycopg executor/registry, giao diện operation dùng chung, Preview Mode, Docker và CI. Migration 004 cài SQL nghiệp vụ HR & Analytics → Inventory → Sales, nhưng 38 operation runtime vẫn PENDING đến M3; PDF gốc không được commit vì chứa dữ liệu cá nhân.

## Lệnh chạy

`Copy-Item .env.example .env; docker compose up --build` khởi động giao diện tại `http://localhost:8000`, Swagger tại `/docs` và PostgreSQL tại `localhost:5432`. Chạy test bằng `docker compose exec app pytest -q`, lint bằng `docker compose exec app ruff check .`, và migration bằng `docker compose exec app python scripts/migrate.py`.

## Kết quả kiểm chứng

Rehearsal M2 dùng Python 3.12, uv và PostgreSQL 17 cách ly. `tests/test_business_migration.py` kiểm tra fresh/upgrade/data/collision/rollback/replay/sequence; cross-module và toàn suite phải PASS trước delivery. Migration chạy lại không reset sequence, checksum 001–003 giữ nguyên và Registry vẫn PENDING.

## Triển khai và phục hồi migration 004

Trước database thật: tạo và kiểm tra backup, xác nhận quyền triển khai, mở cửa sổ bảo trì không có tiến trình nghiệp vụ ghi dữ liệu, rồi chạy runner một lần. Preflight sẽ dừng nếu schema đích có object trùng tên hoặc có dòng bán lịch sử thiếu công thức. Khi bị chặn, không DROP object, không sửa dữ liệu tùy tiện và không sửa checksum; giữ database nguyên trạng, thu thập lỗi và xin quyết định xử lý riêng.

Runner bao migration trong transaction. Lỗi preflight, DDL, sequence hoặc smoke test rollback toàn bộ 004 và không ghi history thành công. Recovery là xác minh dữ liệu/object/history còn nguyên, khôi phục backup nếu có thay đổi ngoài runner, giải quyết nguyên nhân đã duyệt rồi chạy lại.

## Công việc tiếp theo

Checkpoint tiếp theo là M3 nghiệm thu 38 operation và quyết định bật Registry. Không tự chuyển operation sang `IMPLEMENTED` chỉ vì migration 004 đã cài thành công.

## Trạng thái GitHub

Kho mã nguồn: `https://github.com/theanh-28/food-beverage-chain-management.git`. PR #1 đã được merge vào `main` và nhánh review đã được xóa. Commit và remote SHA hiện hành được ghi trong thông điệp bàn giao sau lần cập nhật này.
