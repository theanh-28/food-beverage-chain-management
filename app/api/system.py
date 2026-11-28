import logging

from fastapi import APIRouter, HTTPException
from psycopg import Error as PsycopgError

from app.config import settings
from app.db.executor import SqlExecutor
from app.db.registry import get_operation, operation_data

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Hệ thống"])
BUSINESS_TABLES = {
    "chi_nhanh", "nhan_vien", "nhan_vien_quyen", "phan_cong", "nha_cung_cap",
    "phieu_nhap", "chi_tiet_nhap", "nguyen_lieu", "san_pham", "cong_thuc", "ton",
    "don_hang", "dong_don",
}


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": settings.app_mode}


@router.get("/ready")
def ready() -> dict[str, str | int]:
    if settings.app_mode == "preview":
        return {"status": "preview", "database": "not_used"}
    try:
        rows = SqlExecutor().execute_technical(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
        )
        missing = BUSINESS_TABLES - {row["table_name"] for row in rows}
        if missing:
            raise HTTPException(503, {"code": "SCHEMA_INCOMPLETE", "message": "Schema nền tảng chưa đủ 13 bảng nghiệp vụ.", "missing_count": len(missing)})
        return {"status": "ready", "database": "connected", "business_table_count": len(BUSINESS_TABLES)}
    except HTTPException:
        raise
    except (PsycopgError, RuntimeError) as exc:
        logger.exception("Database chưa sẵn sàng")
        raise HTTPException(503, {"code": "DATABASE_UNAVAILABLE", "message": "Không thể kết nối cơ sở dữ liệu."}) from exc


@router.get("/api/system/status")
def status() -> dict:
    return {"mode": settings.app_mode, "operations": operation_data()}


@router.get("/api/system/schema")
def schema() -> dict:
    if settings.app_mode == "preview":
        return {"mode": "preview", "tables": []}
    try:
        operation = get_operation("system.list_tables")
        if operation is None:
            raise RuntimeError("Thiếu operation metadata hệ thống")
        rows = SqlExecutor().execute_operation(operation)
        return {"tables": rows}
    except (PsycopgError, RuntimeError) as exc:
        logger.exception("Không đọc được metadata schema")
        raise HTTPException(503, {"code": "DATABASE_UNAVAILABLE", "message": "Không thể đọc schema cơ sở dữ liệu."}) from exc
