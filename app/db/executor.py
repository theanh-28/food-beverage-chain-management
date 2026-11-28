from pathlib import Path
from typing import Any
from psycopg.rows import dict_row
from app.db.connection import database_connection

ROOT = Path(__file__).resolve().parents[2]

class SqlExecutor:
    def execute_file(self, path: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        sql_path = (ROOT / path).resolve()
        if ROOT not in sql_path.parents or not sql_path.is_file():
            raise ValueError("SQL file must be a repository file")
        statement = sql_path.read_text(encoding="utf-8").strip()
        if not statement or statement.startswith("-- PENDING"):
            raise ValueError("SQL operation is pending")
        with database_connection() as connection:
            try:
                with connection.cursor(row_factory=dict_row) as cur:
                    cur.execute(statement, params or {})
                    return cur.fetchall() if cur.description else []
            except Exception:
                connection.rollback()
                raise

    def execute_technical(self, statement: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with database_connection() as connection:
            try:
                with connection.cursor(row_factory=dict_row) as cur:
                    cur.execute(statement, params)
                    return cur.fetchall() if cur.description else []
            except Exception:
                connection.rollback()
                raise
