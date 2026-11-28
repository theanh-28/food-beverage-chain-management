import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from psycopg import Error as PsycopgError

from app.config import settings
from app.db.executor import SqlConfigurationError, SqlExecutor
from app.db.registry import get_operation

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Tích hợp SQL"])


class OperationRequest(BaseModel):
    """Payload chung: tên tham số phải trùng placeholder trong contract SQL."""

    params: dict[str, Any] = Field(default_factory=dict)


def run_registered_operation(operation_id: str, params: dict[str, Any]) -> dict[str, Any]:
    operation = get_operation(operation_id)
    if operation is None:
        raise HTTPException(404, {"code": "OPERATION_NOT_FOUND", "message": "Không tìm thấy SQL operation đã đăng ký."})
    if operation.status != "IMPLEMENTED":
        raise HTTPException(501, {"code": "SQL_NOT_IMPLEMENTED", "message": "Nghiệp vụ SQL đang chờ thành viên triển khai.", "operation": operation_id})
    if settings.app_mode == "preview":
        raise HTTPException(501, {"code": "PREVIEW_SQL_DISABLED", "message": "Preview Mode không thực thi SQL hoặc thao tác ghi.", "operation": operation_id})
    try:
        return {"operation": operation_id, "rows": SqlExecutor().execute_operation(operation, params)}
    except SqlConfigurationError as exc:
        logger.exception("Lỗi cấu hình operation %s", operation_id)
        raise HTTPException(500, {"code": "SQL_CONFIGURATION_ERROR", "message": "Cấu hình SQL operation không hợp lệ.", "operation": operation_id}) from exc
    except PsycopgError as exc:
        logger.exception("Lỗi PostgreSQL khi chạy operation %s", operation_id)
        raise HTTPException(503, {"code": "DATABASE_UNAVAILABLE", "message": "Không thể thực thi operation do cơ sở dữ liệu chưa sẵn sàng.", "operation": operation_id}) from exc


@router.post("/api/operations/{operation_id}")
def execute_operation(operation_id: str, request: OperationRequest):
    return run_registered_operation(operation_id, request.params)


@router.get("/api/operations/{operation_id}")
def execute_query_operation(operation_id: str):
    return run_registered_operation(operation_id, {})
