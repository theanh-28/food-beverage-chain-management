"""Cổng API chung: Registry quyết định operation, SQL thực hiện nghiệp vụ."""

import logging
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from psycopg import Error as PsycopgError
from psycopg.errors import CheckViolation, ForeignKeyViolation, NotNullViolation, RaiseException, UniqueViolation
from psycopg.errors import OperationalError
from psycopg.types.json import Jsonb

from app.config import settings
from app.db.executor import SqlConfigurationError, SqlExecutor
from app.db.registry import MISSING, get_operation

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Tích hợp SQL"])
DATE_RANGE_OPERATIONS = {
    "analytics.dashboard",
    "analytics.revenue",
    "analytics.top_products",
    "analytics.inventory_flow",
    "sales.list_orders",
    "inventory.list_receipts",
}


class OperationRequest(BaseModel):
    """Dữ liệu gửi lên: tên tham số phải trùng vị trí tham số trong hợp đồng SQL."""

    params: dict[str, Any] = Field(default_factory=dict)


def run_registered_operation(operation_id: str, params: dict[str, Any]) -> dict[str, Any]:
    """Kiểm tra hợp đồng tham số, chuyển kiểu và ánh xạ lỗi SQL cho một operation đã đăng ký."""

    # Không nhận câu lệnh SQL trực tiếp từ HTTP request.
    # Chỉ thực thi những operation đã đăng ký trong Registry.
    operation = get_operation(operation_id)
    if operation is None:
        raise HTTPException(404, {"code": "OPERATION_NOT_FOUND", "message": "Không tìm thấy SQL operation đã đăng ký."})
    if operation.status != "IMPLEMENTED":
        raise HTTPException(501, {"code": "SQL_NOT_IMPLEMENTED", "message": "Nghiệp vụ SQL đang chờ thành viên triển khai.", "operation": operation_id})
    if settings.app_mode == "preview":
        raise HTTPException(501, {"code": "PREVIEW_SQL_DISABLED", "message": "Preview Mode không thực thi SQL hoặc thao tác ghi.", "operation": operation_id})
    supplied = dict(params)
    # Phân biệt trường không được truyền vào với trường có giá trị NULL.
    # Giá trị mặc định chỉ áp dụng khi trường không được truyền; NULL tường minh phải qua kiểm tra nullable.
    for spec in operation.params:
        if spec.name not in supplied and spec.default is not MISSING:
            supplied[spec.name] = spec.default
    missing = [name for name in operation.required_params if name not in supplied or supplied[name] is None]
    if missing:
        raise HTTPException(422, {"code": "INVALID_PARAMETERS", "message": "Thiếu tham số bắt buộc.", "fields": missing})
    unknown = set(supplied) - {spec.name for spec in operation.params}
    if unknown:
        raise HTTPException(422, {"code": "INVALID_PARAMETERS", "message": "Có tham số không thuộc contract.", "fields": sorted(unknown)})
    adapted = dict(supplied)
    # Ép kiểu ở biên API trước khi Psycopg gắn tham số. bool không được coi là integer,
    # dù Python định nghĩa bool là lớp con của int.
    for spec in operation.params:
        value = supplied.get(spec.name)
        if value is None:
            if spec.required and not spec.nullable:
                raise HTTPException(422, {"code": "INVALID_PARAMETERS", "message": f"{spec.name} không được NULL.", "fields": [spec.name]})
            continue
        expected = {"string": str, "integer": int, "decimal": (int, float, str), "boolean": bool, "date": str, "time": str, "timestamp": str, "json": dict, "lines": list}[spec.type]
        if not isinstance(value, expected) or (spec.type == "integer" and isinstance(value, bool)):
            raise HTTPException(422, {"code": "INVALID_PARAMETERS", "message": f"Tham số {spec.name} không đúng kiểu {spec.type}.", "fields": [spec.name]})
        if spec.type == "integer" and not -(2**31) <= value <= 2**31 - 1:
            raise HTTPException(422, {"code": "INVALID_PARAMETERS", "message": f"Tham số {spec.name} vượt miền integer 32-bit.", "fields": [spec.name]})
        try:
            # Chuyển số sang Decimal qua chuỗi để tránh sai số dấu phẩy động khi gửi xuống SQL.
            if spec.type == "decimal":
                adapted[spec.name] = Decimal(str(value))
                if not adapted[spec.name].is_finite():
                    raise ValueError("decimal phải hữu hạn")
            elif spec.type == "date":
                adapted[spec.name] = date.fromisoformat(value)
            elif spec.type == "time":
                adapted[spec.name] = time.fromisoformat(value)
            elif spec.type == "timestamp":
                adapted[spec.name] = datetime.fromisoformat(value)
            elif spec.type in {"json", "lines"}:
                adapted[spec.name] = Jsonb(value)
        except (InvalidOperation, ValueError) as exc:
            raise HTTPException(422, {"code": "INVALID_PARAMETERS", "message": f"Giá trị {spec.name} không hợp lệ.", "fields": [spec.name]}) from exc
    if operation_id in DATE_RANGE_OPERATIONS:
        date_from = adapted.get("date_from")
        date_to = adapted.get("date_to")
        if date_from is not None and date_to is not None and date_from > date_to:
            raise HTTPException(
                422,
                {
                    "code": "INVALID_PARAMETERS",
                    "message": "Ngày bắt đầu không được sau ngày kết thúc",
                    "fields": ["date_from", "date_to"],
                },
            )
    try:
        return {"operation": operation_id, "rows": SqlExecutor().execute_operation(operation, adapted)}
    except SqlConfigurationError as exc:
        # Ràng buộc nền tảng có mã phản hồi riêng; RAISE EXCEPTION trong function là lỗi
        # nghiệp vụ. Lỗi kết nối hoặc cấu hình không được báo như lỗi dữ liệu đầu vào.
        logger.exception("Lỗi cấu hình operation %s", operation_id)
        raise HTTPException(500, {"code": "SQL_CONFIGURATION_ERROR", "message": "Cấu hình SQL operation không hợp lệ.", "operation": operation_id}) from exc
    except (UniqueViolation, ForeignKeyViolation) as exc:
        logger.info("Vi phạm ràng buộc dữ liệu: %s", operation_id)
        raise HTTPException(409, {"code": "DATA_CONFLICT", "message": "Dữ liệu trùng hoặc đang được tham chiếu.", "operation": operation_id}) from exc
    except (CheckViolation, NotNullViolation) as exc:
        logger.info("Dữ liệu không hợp lệ: %s", operation_id)
        raise HTTPException(422, {"code": "DATA_CONSTRAINT_VIOLATION", "message": "Dữ liệu không thỏa ràng buộc nền tảng.", "operation": operation_id}) from exc
    except RaiseException as exc:
        logger.info("SQL nghiệp vụ từ chối yêu cầu: %s", operation_id)
        raise HTTPException(400, {"code": "BUSINESS_RULE_VIOLATION", "message": "Nghiệp vụ SQL từ chối yêu cầu.", "operation": operation_id}) from exc
    except OperationalError as exc:
        logger.exception("Lỗi PostgreSQL khi chạy operation %s", operation_id)
        raise HTTPException(503, {"code": "DATABASE_UNAVAILABLE", "message": "Không thể thực thi operation do cơ sở dữ liệu chưa sẵn sàng.", "operation": operation_id}) from exc
    except RuntimeError as exc:
        logger.exception("Cấu hình database chưa sẵn sàng cho operation %s", operation_id)
        raise HTTPException(503, {"code": "DATABASE_UNAVAILABLE", "message": "Không thể thực thi operation do cơ sở dữ liệu chưa được cấu hình.", "operation": operation_id}) from exc
    except PsycopgError as exc:
        logger.exception("Lỗi PostgreSQL khi chạy operation %s", operation_id)
        raise HTTPException(500, {"code": "DATABASE_ERROR", "message": "Cơ sở dữ liệu không thể xử lý yêu cầu.", "operation": operation_id}) from exc


@router.post("/api/operations/{operation_id}")
def execute_operation(operation_id: str, request: OperationRequest):
    """Nhận yêu cầu POST cho truy vấn và thao tác ghi; thân yêu cầu chỉ chứa tham số của operation."""

    return run_registered_operation(operation_id, request.params)


@router.get("/api/operations/{operation_id}")
def execute_query_operation(operation_id: str):
    """Nhận yêu cầu GET cho các truy vấn được đánh dấu allow_get trong Registry."""

    operation = get_operation(operation_id)
    if operation is None:
        raise HTTPException(404, {"code": "OPERATION_NOT_FOUND", "message": "Không tìm thấy SQL operation đã đăng ký."})
    if not operation.allow_get or operation.kind != "query":
        raise HTTPException(405, {"code": "METHOD_NOT_ALLOWED", "message": "Operation này phải được gọi bằng POST."})
    return run_registered_operation(operation_id, {})
