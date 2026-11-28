# Bàn giao nền tảng MVP

Trạng thái bàn giao: **MVP_FOUNDATION_READY** và **SQL_PENDING**. Không phải `PROJECT_COMPLETED`.

## Điều tra checksum 003

Git blob dùng LF có SHA-256 `adfa9d39263619c259e5ac3aca9cd0f651eb841a5eca86a2bff5137c6f99aae2`, trùng checksum PostgreSQL. `core.autocrlf=true` từng làm working tree thành CRLF (`c894…`). `.gitattributes` cố định LF cho migration; khôi phục raw Git blob cho 003 làm byte, image Docker và PostgreSQL khớp lại. Volume cũ được giữ nguyên; migration chạy lại thành công.

## Result

Nền tảng gồm DDL PostgreSQL 17 cho 13 bảng, migration idempotent/checksum, FastAPI/Psycopg executor/registry, giao diện operation dùng chung, Preview Mode, Docker và CI. SQL nghiệp vụ vẫn PENDING; PDF gốc không được commit vì chứa dữ liệu cá nhân.

## Commands

`Copy-Item .env.example .env; docker compose up --build` starts UI at `http://localhost:8000`, docs at `/docs`, and DB at `localhost:5432`. `docker compose exec app pytest` runs tests. `docker compose exec app ruff check .` runs lint. Migration: `docker compose exec app python scripts/migrate.py`.

## Verification record

Xác minh Docker gần nhất: `pytest` trong container có **20 passed**; `ruff check .` passed. PostgreSQL 17 và FastAPI khởi động thành công, `/ready` xác nhận 13 bảng nghiệp vụ, metadata có 38 operation nghiệp vụ và `/sql-status` trả 200. Migration chạy lại idempotent và không reset dữ liệu. Không test SQL nghiệp vụ nào được đánh dấu passed.

## Next work

Start with `docs/tasks/SALES.md`, `docs/tasks/INVENTORY.md`, or `docs/tasks/HR_ANALYTICS.md`, write only in the matching `database/modules/` path, update the contract/registry, test, then submit a PR using the template.

## GitHub state

Repository: `https://github.com/theanh-28/food-beverage-chain-management.git`. Baseline was pushed to `main`; the exact final commit and its matching remote SHA are recorded in the delivery message after this document's final update. No pull request was needed because the remote had no prior refs.
