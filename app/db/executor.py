"""Thực thi SQL đã đăng ký, không nhận SQL tự do từ HTTP request."""

from pathlib import Path
import re
from typing import Any

from psycopg.rows import dict_row

from app.db.connection import database_connection
from app.db.registry import Operation

ROOT = Path(__file__).resolve().parents[2]


class SqlConfigurationError(ValueError):
    """Operation đã đăng ký nhưng file SQL không hợp lệ."""


class SqlExecutor:
    def execute_operation(self, operation: Operation, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Dùng một transaction kỹ thuật; nghiệp vụ nhiều bước tự định nghĩa contract riêng."""
        sql_path = self._resolve(operation.path)
        statement = sql_path.read_text(encoding="utf-8").strip()
        # Registry quyết định trạng thái; chỉ từ chối file không có câu lệnh nào ngoài comment.
        executable = re.sub(r"/\*.*?\*/|--[^\r\n]*", "", statement, flags=re.DOTALL).strip()
        if not executable:
            raise SqlConfigurationError(f"Operation {operation.id} chưa có SQL thực thi hợp lệ")
        with database_connection() as connection:
            try:
                with connection.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(statement, params or {})
                    rows = cursor.fetchall() if cursor.description else []
                connection.commit()
                return rows
            except Exception:
                connection.rollback()
                raise

    def execute_technical(self, statement: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with database_connection() as connection:
            try:
                with connection.cursor(row_factory=dict_row) as cursor:
                    cursor.execute(statement, params)
                    rows = cursor.fetchall() if cursor.description else []
                connection.commit()
                return rows
            except Exception:
                connection.rollback()
                raise

    @staticmethod
    def _resolve(path: str) -> Path:
        sql_path = (ROOT / path).resolve()
        if ROOT not in sql_path.parents or not sql_path.is_file():
            raise SqlConfigurationError("File SQL của operation không tồn tại hoặc nằm ngoài repository")
        return sql_path
