-- Fixture: kiểm chứng Decimal, ngày và JSONB được Psycopg truyền đúng tới PostgreSQL.
SELECT %(amount)s::numeric AS amount, %(day)s::date AS day, %(payload)s::jsonb AS payload;
