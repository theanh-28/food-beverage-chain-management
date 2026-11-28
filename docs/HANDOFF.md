# Bàn giao nền tảng MVP

Trạng thái bàn giao: **MVP_FOUNDATION_READY** và **SQL_PENDING**. Không phải `PROJECT_COMPLETED`.

## Điều tra checksum 003

Git blob dùng LF có SHA-256 `adfa9d39263619c259e5ac3aca9cd0f651eb841a5eca86a2bff5137c6f99aae2`, trùng checksum PostgreSQL. `core.autocrlf=true` từng làm working tree thành CRLF (`c894…`). `.gitattributes` cố định LF cho migration; khôi phục raw Git blob cho 003 làm byte, image Docker và PostgreSQL khớp lại. Volume cũ được giữ nguyên; migration chạy lại thành công.

## Kết quả

Nền tảng gồm DDL PostgreSQL 17 cho 13 bảng, migration idempotent/checksum, FastAPI/Psycopg executor/registry, giao diện operation dùng chung, Preview Mode, Docker và CI. SQL nghiệp vụ vẫn PENDING; PDF gốc không được commit vì chứa dữ liệu cá nhân.

## Lệnh chạy

`Copy-Item .env.example .env; docker compose up --build` khởi động giao diện tại `http://localhost:8000`, Swagger tại `/docs` và PostgreSQL tại `localhost:5432`. Chạy test bằng `docker compose exec app pytest -q`, lint bằng `docker compose exec app ruff check .`, và migration bằng `docker compose exec app python scripts/migrate.py`.

## Kết quả kiểm chứng

Xác minh Docker gần nhất: image Python 3.12 chạy `uv sync --locked --extra dev`, `pytest -q` có **21 passed** và `ruff check .` passed. PostgreSQL 17 và FastAPI khởi động thành công; `/ready` xác nhận 13 bảng nghiệp vụ, metadata có 38 operation nghiệp vụ PENDING và `/api/system/schema` dùng SQL metadata đã đăng ký. Migration chạy lại idempotent, checksum không đổi và không reset dữ liệu. Không test SQL nghiệp vụ nào được đánh dấu passed.

## Công việc tiếp theo

Bắt đầu từ `docs/tasks/SALES.md`, `docs/tasks/INVENTORY.md` hoặc `docs/tasks/HR_ANALYTICS.md`; chỉ viết trong đường dẫn `database/modules/` tương ứng, cập nhật contract/registry, kiểm thử rồi gửi Pull Request theo template.

## Trạng thái GitHub

Kho mã nguồn: `https://github.com/theanh-28/food-beverage-chain-management.git`. PR #1 đã được merge vào `main` và nhánh review đã được xóa. Commit và remote SHA hiện hành được ghi trong thông điệp bàn giao sau lần cập nhật này.
