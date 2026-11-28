from contextlib import contextmanager
from psycopg import connect
from app.config import settings


@contextmanager
def database_connection():
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL chưa được cấu hình")
    with connect(settings.database_url) as connection:
        yield connection
