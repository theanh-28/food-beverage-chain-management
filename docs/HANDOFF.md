# Bàn giao nền tảng MVP

Trạng thái bàn giao: **MVP_FOUNDATION_READY** và **SQL_PENDING**. Không phải `PROJECT_COMPLETED`.

## Điều tra checksum 003

Git blob dùng LF có SHA-256 `adfa9d39263619c259e5ac3aca9cd0f651eb841a5eca86a2bff5137c6f99aae2`, trùng checksum PostgreSQL. Working tree Windows có CRLF và SHA-256 `c894e559bed129c804d86e42281fa022f0227db47d9ae3fc55d02dfdd898e8b3` do `core.autocrlf=true`; Docker copy CRLF nên runner báo mismatch. Migration không bị sửa trong Git. Không thay volume/checksum; cần dùng checkout LF hoặc normalize byte trước khi chạy trên volume cũ.

## Result

Nền tảng gồm DDL PostgreSQL 17 cho 13 bảng, migration idempotent/checksum, FastAPI/Psycopg executor/registry, giao diện operation dùng chung, Preview Mode, Docker và CI. SQL nghiệp vụ vẫn PENDING; PDF gốc không được commit vì chứa dữ liệu cá nhân.

## Commands

`Copy-Item .env.example .env; docker compose up --build` starts UI at `http://localhost:8000`, docs at `/docs`, and DB at `localhost:5432`. `docker compose exec app pytest` runs tests. `docker compose exec app ruff check .` runs lint. Migration: `docker compose exec app python scripts/migrate.py`.

## Verification record

Xác minh Docker gần nhất được cập nhật sau bản vá metadata registry; `pytest` và `ruff check .` phải được chạy trước khi merge PR #1. PostgreSQL 17 và FastAPI khởi động thành công, `/ready` xác nhận 13 bảng nghiệp vụ. Migration chạy lại idempotent và không reset dữ liệu. Không test SQL nghiệp vụ nào được đánh dấu passed.

## Next work

Start with `docs/tasks/SALES.md`, `docs/tasks/INVENTORY.md`, or `docs/tasks/HR_ANALYTICS.md`, write only in the matching `database/modules/` path, update the contract/registry, test, then submit a PR using the template.

## GitHub state

Repository: `https://github.com/theanh-28/food-beverage-chain-management.git`. Baseline was pushed to `main`; the exact final commit and its matching remote SHA are recorded in the delivery message after this document's final update. No pull request was needed because the remote had no prior refs.
