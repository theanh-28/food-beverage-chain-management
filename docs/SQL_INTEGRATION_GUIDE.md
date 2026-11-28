# SQL integration guide

1. Put a named SQL file under your assigned `database/modules/<module>/` subfolder.
2. Add its input/output/error/transaction contract to `docs/SQL_CONTRACTS.md` and register an `Operation` in `app/db/registry.py` only after review.
3. Use Psycopg named parameters such as `%(branch_id)s`; never concatenate request text.
4. Mark incomplete work `PENDING`; the API returns HTTP 501 until implementation is reviewed.
5. Put schema changes in a numbered reviewed migration; do not alter prior migrations after shared use.
6. Test with `pytest` and call the registered API. Direct use: `psql "$env:DATABASE_URL" -f database/modules/.../file.sql`.

Executor result columns become JSON keys. Procedures needing an all-or-nothing multi-step flow must define transaction ownership in their contract; backend must not commit each business step separately.
