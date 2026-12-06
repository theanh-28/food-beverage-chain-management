"""Thực thi SQL đã đăng ký, không nhận SQL tự do từ yêu cầu HTTP."""

from pathlib import Path
from decimal import Decimal
import re
from typing import Any

from psycopg.rows import dict_row

from app.db.connection import database_connection
from app.db.registry import Operation

ROOT = Path(__file__).resolve().parents[2]

# JSON/JSONB có thể trả số thập phân nguyên dưới dạng int.
# Các trường sau vẫn được chuyển thành chuỗi để không mất độ chính xác của Decimal.
NESTED_DECIMAL_FIELDS = {
    "sales.order_detail": {"lines": {"unit_price"}},
    "inventory.receipt_detail": {"lines": {"quantity", "unit_price"}},
    "inventory.create_receipt": {"lines": {"quantity", "unit_price"}},
}


def _decimal_text(value: Decimal | int) -> str:
    """Giữ biểu diễn thập phân khi đưa giá trị SQL vào phản hồi JSON."""

    return str(value)


def _response_value(value: Any, nested_fields: dict[str, set[str]] | None = None) -> Any:
    """Chuyển giá trị Decimal lồng trong dòng kết quả và JSONB theo hợp đồng dữ liệu."""

    if isinstance(value, Decimal):
        return _decimal_text(value)
    if isinstance(value, list):
        return [_response_value(item) for item in value]
    if isinstance(value, dict):
        result = {key: _response_value(item) for key, item in value.items()}
        for container, decimal_fields in (nested_fields or {}).items():
            items = value.get(container)
            if not isinstance(items, list):
                continue
            result[container] = [
                {
                    key: _decimal_text(item[key])
                    if key in decimal_fields and isinstance(item.get(key), (Decimal, int)) and not isinstance(item.get(key), bool)
                    else _response_value(item.get(key))
                    for key in item
                }
                if isinstance(item, dict) else _response_value(item)
                for item in items
            ]
        return result
    return value


class SqlConfigurationError(ValueError):
    """Operation đã đăng ký nhưng file SQL không hợp lệ."""


class SqlExecutor:
    """Chỉ chạy file SQL đã đăng ký; technical SQL chỉ dành cho route hệ thống."""

    def execute_operation(self, operation: Operation, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Gắn tham số và xác nhận một operation; lỗi sẽ hoàn tác giao dịch."""
        sql_path = self._resolve(operation.path)
        statement = sql_path.read_text(encoding="utf-8").strip()
        # Registry quyết định trạng thái; chỉ từ chối file không có câu lệnh nào ngoài comment.
        # Đây là kiểm tra file rỗng, không phải bộ phân tích SQL hay nơi nhận SQL từ yêu cầu.
        executable = re.sub(r"/\*.*?\*/|--[^\r\n]*", "", statement, flags=re.DOTALL).strip()
        if not executable:
            raise SqlConfigurationError(f"Operation {operation.id} chưa có SQL thực thi hợp lệ")
        with database_connection() as connection:
            try:
                with connection.cursor(row_factory=dict_row) as cursor:
                    # Psycopg truyền tham số vào vị trí tham số SQL; không nối trực tiếp dữ liệu vào chuỗi SQL.
                    cursor.execute(statement, params or {})
                    rows = cursor.fetchall() if cursor.description else []
                connection.commit()
                nested_fields = NESTED_DECIMAL_FIELDS.get(operation.id)
                return [_response_value(row, nested_fields) for row in rows]
            except Exception:
                connection.rollback()
                raise

    def execute_technical(self, statement: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        """Chạy truy vấn siêu dữ liệu cố định do backend cung cấp cho kiểm tra sẵn sàng và schema."""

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
        """Chặn đường dẫn thoát repository trước khi đọc file SQL của Registry."""

        sql_path = (ROOT / path).resolve()
        if ROOT not in sql_path.parents or not sql_path.is_file():
            raise SqlConfigurationError("File SQL của operation không tồn tại hoặc nằm ngoài repository")
        return sql_path
