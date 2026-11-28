-- Kiểm chứng Decimal, Date và JSONB đi qua API, Executor và PostgreSQL.
SELECT %(amount)s::numeric AS amount, %(day)s::date AS day, %(payload)s::jsonb AS payload;
