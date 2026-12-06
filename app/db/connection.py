"""Tạo kết nối theo cấu hình; mỗi nơi gọi tự quản lý giao dịch của mình."""

from contextlib import contextmanager
from decimal import Decimal
import json

from psycopg import connect
from psycopg.types.json import set_json_loads
from app.config import settings


# Đọc số thập phân trong JSONB bằng Decimal để tránh sai số nhị phân khi xử lý giá tiền.
set_json_loads(lambda value: json.loads(value, parse_float=Decimal))


@contextmanager
def database_connection():
    """Mở kết nối theo DATABASE_URL và tự động đóng khi thoát khỏi khối with."""

    if not settings.database_url:
        raise RuntimeError("DATABASE_URL chưa được cấu hình")
    with connect(settings.database_url) as connection:
        yield connection
