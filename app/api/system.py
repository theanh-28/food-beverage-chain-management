"""Health, readiness, trạng thái Registry và metadata schema của ứng dụng."""

import logging
from hashlib import sha256
from pathlib import Path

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
ROOT = Path(__file__).resolve().parents[2]
MIGRATION_004 = ROOT / "database/migrations/004_install_business_objects.sql"
MIGRATION_005 = ROOT / "database/migrations/005_nonempty_identifiers.sql"
MIGRATION_006 = ROOT / "database/migrations/006_numeric_domain_validation.sql"
MIGRATION_007 = ROOT / "database/migrations/007_integrity_and_date_validation.sql"
MIGRATION_008 = ROOT / "database/migrations/008_sales_confirmation_integrity.sql"
NONEMPTY_IDENTIFIERS = {
    "chi_nhanh": "ma_cn", "nhan_vien": "ma_nv", "nha_cung_cap": "ma_ncc",
    "nguyen_lieu": "ma_nl", "san_pham": "ma_sp", "phieu_nhap": "so_phieu",
    "don_hang": "ma_don", "nhan_vien_quyen": "quyen_thao_tac",
}
NONEMPTY_TEXT_VARCHAR = (
    ("chi_nhanh", "ten_cn"), ("chi_nhanh", "sdt_cn"),
    ("nhan_vien", "ho_ten"), ("nhan_vien", "sdt_nv"), ("nhan_vien", "email_nv"), ("nhan_vien", "chuc_vu"),
    ("nha_cung_cap", "ten_ncc"), ("nha_cung_cap", "sdt_ncc"),
    ("nguyen_lieu", "ten_nl"), ("nguyen_lieu", "don_vi_tinh"),
    ("san_pham", "ten_mon"), ("san_pham", "kich_co"),
    ("phan_cong", "nhiem_vu"),
)
NONEMPTY_TEXT_COLUMNS = (
    ("chi_nhanh", "dia_chi_cn"),
    ("nha_cung_cap", "dia_chi_ncc"),
)
BUSINESS_FUNCTIONS = {
    "fn_check_employee_permission(text, text, text, timestamp with time zone)",
    "fn_hr_validate_object(jsonb, text[], text[], text[])", "fn_hr_save_employee(jsonb)",
    "fn_hr_save_branch(jsonb)", "fn_hr_save_assignment(jsonb)", "fn_hr_save_permissions(text, jsonb)",
    "fn_hr_top_products(text, date, date)", "fn_hr_revenue(text, date, date, text)",
    "fn_inventory_check_amount(numeric, integer)", "fn_inventory_validate(jsonb, text[], text[])",
    "fn_inventory_save_product(jsonb)", "fn_inventory_save_ingredient(jsonb)",
    "fn_inventory_save_supplier(jsonb)", "fn_inventory_lines(jsonb, boolean)",
    "fn_inventory_save_recipe(text, jsonb)", "fn_inventory_require_recipe()",
    "fn_inventory_create_receipt(jsonb, jsonb)", "fn_calculate_inventory(text, date, date)",
    "fn_inventory_set_threshold(text, text, numeric)", "fn_calculate_order_totals(text)",
    "fn_sales_require_permission(text, text, text, timestamp with time zone)",
    "fn_sales_validate_customer(jsonb)", "fn_sales_create_draft(text, text, text, jsonb)",
    "fn_sales_add_line(text, text, integer, integer, text)",
    "fn_sales_update_line(text, integer, integer, text)", "fn_sales_delete_line(text, integer)",
    "fn_sales_update_order(text, text, text, numeric, jsonb)",
    "fn_sales_confirm_order(text, text)", "fn_sales_pay_order(text, text, text)",
    "fn_sales_change_status(text, text, text)",
}
BUSINESS_VIEWS = {
    "vw_hr_employee", "vw_hr_branch", "vw_hr_assignment", "vw_hr_paid_orders",
    "vw_inventory_product", "vw_inventory_ingredient", "vw_inventory_supplier",
    "vw_inventory_receipt", "vw_inventory_receipt_lines", "vw_inventory_stock",
}
BUSINESS_SEQUENCES = {"seq_inventory_receipt", "seq_sales_order_id"}


@router.get("/health")
def health() -> dict[str, str]:
    """Kiểm tra tiến trình đang hoạt động; chưa chứng minh cơ sở dữ liệu đã sẵn sàng."""

    return {"status": "ok", "mode": settings.app_mode}


@router.get("/ready")
def ready() -> dict[str, str | int]:
    """Xác minh 13 bảng, lịch sử checksum và object nghiệp vụ cần cho MVP."""

    # Chế độ xem trước không kết nối PostgreSQL; trả về trạng thái preview thay vì ready.
    if settings.app_mode == "preview":
        return {"status": "preview", "database": "not_used"}
    try:
        executor = SqlExecutor()
        rows = executor.execute_technical(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = current_schema() AND table_type = 'BASE TABLE'"
        )
        missing = BUSINESS_TABLES - {row["table_name"] for row in rows}
        if missing:
            raise HTTPException(503, {"code": "SCHEMA_INCOMPLETE", "message": "Schema nền tảng chưa đủ 13 bảng nghiệp vụ.", "missing_count": len(missing)})
        # So file migration với schema_migrations để phát hiện DB cài thiếu
        # hoặc mã migration bị sửa sau khi áp dụng.
        for path in (MIGRATION_004, MIGRATION_005, MIGRATION_006, MIGRATION_007, MIGRATION_008):
            migration = executor.execute_technical(
                "SELECT checksum FROM schema_migrations WHERE name = %s", (path.name,)
            )
            if len(migration) != 1 or migration[0]["checksum"] != sha256(path.read_bytes()).hexdigest():
                raise HTTPException(503, {"code": "BUSINESS_SCHEMA_INCOMPLETE", "message": "Migration nghiệp vụ chưa sẵn sàng."})
        # Chữ ký hàm phân biệt các hàm trùng tên khác tham số; view, sequence, trigger và tám
        # ràng buộc CHECK mã định danh được kiểm tra độc lập thay vì chỉ đếm số lượng.
        functions = executor.execute_technical(
            "SELECT p.proname || '(' || oidvectortypes(p.proargtypes) || ')' AS identity "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname=current_schema()"
        )
        views = executor.execute_technical(
            "SELECT c.relname AS name FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname=current_schema() AND c.relkind='v'"
        )
        sequences = executor.execute_technical(
            "SELECT c.relname AS name FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname=current_schema() AND c.relkind='S'"
        )
        triggers = executor.execute_technical(
            "SELECT t.tgname, c.relname, t.tgenabled FROM pg_trigger t "
            "JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace "
            "WHERE n.nspname=current_schema() AND NOT t.tgisinternal"
        )
        constraints = executor.execute_technical(
            "SELECT t.relname AS table_name, c.conname, pg_get_expr(c.conbin,c.conrelid) AS expression "
            "FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid "
            "JOIN pg_namespace n ON n.oid=t.relnamespace "
            "WHERE n.nspname=current_schema() AND c.contype='c' AND c.convalidated"
        )
        whitespace_pattern = "[^[:space:]\u0085\u00a0\u2007\u202f]"
        expected_constraints = {
            (table, f"ck_{table}_{column}_nonempty", f"(({column})::text ~ '{whitespace_pattern}'::text)")
            for table, column in NONEMPTY_IDENTIFIERS.items()
        } | {
            (table, f"ck_{table}_{column}_nonempty", f"(({column})::text ~ '{whitespace_pattern}'::text)")
            for table, column in NONEMPTY_TEXT_VARCHAR
        } | {
            (table, f"ck_{table}_{column}_nonempty", f"({column} ~ '{whitespace_pattern}'::text)")
            for table, column in NONEMPTY_TEXT_COLUMNS
        } | {
            ("don_hang", "ck_don_hang_percentage_range", "(((loai_giam)::text <> 'PHAN_TRAM'::text) OR (gia_tri_giam <= (100)::numeric))"),
            ("don_hang", "ck_don_hang_no_discount_zero", "(((loai_giam)::text <> 'KHONG_GIAM'::text) OR (gia_tri_giam = (0)::numeric))"),
        }
        complete = (
            BUSINESS_FUNCTIONS <= {row["identity"] for row in functions}
            and BUSINESS_VIEWS <= {row["name"] for row in views}
            and BUSINESS_SEQUENCES <= {row["name"] for row in sequences}
            and any(row == {"tgname": "trg_inventory_require_recipe", "relname": "dong_don", "tgenabled": "O"} for row in triggers)
            and expected_constraints <= {
                (row["table_name"], row["conname"], row["expression"]) for row in constraints
            }
        )
        if not complete:
            raise HTTPException(503, {"code": "BUSINESS_SCHEMA_INCOMPLETE", "message": "Database thiếu object nghiệp vụ bắt buộc."})
        return {"status": "ready", "database": "connected", "business_table_count": len(BUSINESS_TABLES)}
    except HTTPException:
        raise
    except (PsycopgError, RuntimeError) as exc:
        logger.exception("Database chưa sẵn sàng")
        raise HTTPException(503, {"code": "DATABASE_UNAVAILABLE", "message": "Không thể kết nối cơ sở dữ liệu."}) from exc


@router.get("/api/system/status")
def status() -> dict:
    """Trả về trạng thái IMPLEMENTED hoặc PENDING của Registry, không truy vấn cơ sở dữ liệu."""

    return {"mode": settings.app_mode, "operations": operation_data()}


@router.get("/api/system/schema")
def schema() -> dict:
    """Đọc danh sách bảng qua thao tác kỹ thuật đã đăng ký."""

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
