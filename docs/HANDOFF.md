# Bàn giao nền tảng MVP

Trạng thái bàn giao: **MVP_FOUNDATION_READY** và **SQL_PENDING**. Không phải `PROJECT_COMPLETED`.

## Result

Foundation contains PostgreSQL 17 DDL for all 13 report tables, idempotent migrations, FastAPI/Psycopg registered executor, API/UI MVP, preview mode, Docker, tests and CI. Business SQL is deliberately pending; see module tasks. The original PDF is excluded because it contains student personal data.

## Commands

`Copy-Item .env.example .env; docker compose up --build` starts UI at `http://localhost:8000`, docs at `/docs`, and DB at `localhost:5432`. `docker compose exec app pytest` runs tests. `docker compose exec app ruff check .` runs lint. Migration: `docker compose exec app python scripts/migrate.py`.

## Verification record

Actual local verification (2026-11-28): `python -m ruff check .` passed; `python -m pytest -q` yielded **5 passed, 2 skipped** (the two PostgreSQL integration tests were skipped only because no local `DATABASE_URL` was configured). Docker Compose successfully built and started PostgreSQL 17 and the FastAPI app; both health checks became healthy. In the Docker database, migration was rerun idempotently, `information_schema` reported **13** business tables, and a deferred transaction successfully inserted the required CHI_NHANH/NHAN_VIEN cycle. No business SQL test is marked passed until implemented. Git state, remote SHA and Actions result are recorded after final push from evidence, not guessed.

## Next work

Start with `docs/tasks/SALES.md`, `docs/tasks/INVENTORY.md`, or `docs/tasks/HR_ANALYTICS.md`, write only in the matching `database/modules/` path, update the contract/registry, test, then submit a PR using the template.

## GitHub state

Repository: `https://github.com/theanh-28/food-beverage-chain-management.git`. Baseline was pushed to `main`; the exact final commit and its matching remote SHA are recorded in the delivery message after this document's final update. No pull request was needed because the remote had no prior refs.
