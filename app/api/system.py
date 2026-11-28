from fastapi import APIRouter, HTTPException
from app.config import settings
from app.db.executor import SqlExecutor
from app.db.registry import operation_data

router = APIRouter(tags=["system"])

@router.get("/health")
def health():
    return {"status": "ok", "mode": settings.app_mode}

@router.get("/ready")
def ready():
    if settings.app_mode == "preview":
        return {"status": "preview", "database": "not used"}
    try:
        tables = SqlExecutor().execute_technical("SELECT count(*) AS count FROM information_schema.tables WHERE table_schema='public' AND table_name IN ('chi_nhanh','nhan_vien','don_hang','ton')")
        if tables[0]["count"] != 4:
            raise RuntimeError("foundation schema is incomplete")
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        raise HTTPException(503, {"code": "DATABASE_NOT_READY", "message": str(exc)}) from exc

@router.get("/api/system/status")
def status():
    return {"mode": settings.app_mode, "operations": operation_data()}

@router.get("/api/system/schema")
def schema():
    if settings.app_mode == "preview":
        return {"mode": "preview", "tables": []}
    try:
        return {"tables": SqlExecutor().execute_file("database/technical/table_counts.sql")}
    except Exception as exc:
        raise HTTPException(503, {"code": "DATABASE_NOT_READY", "message": str(exc)}) from exc
