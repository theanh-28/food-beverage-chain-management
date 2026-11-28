# Food & Beverage Chain Management System

MVP foundation for the database course project. PostgreSQL is the source of truth; business SQL remains **SQL_PENDING** for the assigned student modules.

## Run

```powershell
git clone https://github.com/theanh-28/food-beverage-chain-management.git
cd food-beverage-chain-management
Copy-Item .env.example .env
docker compose up --build
```

Open http://localhost:8000 and Swagger at http://localhost:8000/docs. PostgreSQL is exposed only on `localhost:5432`; development credentials are in `.env` and must be changed for any shared environment. Migrations run once at application container start and never reset data.

For local development install Python 3.12+, run `pip install -e .`, set `DATABASE_URL`, then `python scripts/migrate.py` and `uvicorn app.main:app --reload`. Run `ruff check .` and `pytest`. Use `APP_MODE=preview` to inspect the UI without PostgreSQL; it is visibly labelled and never simulates transactions.

See [database README](database/README.md), [SQL contracts](docs/SQL_CONTRACTS.md), and [handoff](docs/HANDOFF.md).
