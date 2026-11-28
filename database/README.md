# Database

Run `python scripts/migrate.py` with `DATABASE_URL` against a PostgreSQL 17 database. The runner records applied files in `schema_migrations` and does not reset data. `migrations/` is foundation only; business migrations must be reviewed and registered separately. All business folders intentionally contain contracts and task notes, not solutions.
