from contextlib import contextmanager
from decimal import Decimal
import json

from psycopg import connect
from psycopg.types.json import set_json_loads
from app.config import settings


set_json_loads(lambda value: json.loads(value, parse_float=Decimal))


@contextmanager
def database_connection():
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL chưa được cấu hình")
    with connect(settings.database_url) as connection:
        yield connection
