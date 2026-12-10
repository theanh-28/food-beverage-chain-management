"""Kiểm thử toàn vẹn dữ liệu, mốc ngày HR và khoảng ngày đảo ngược (Phase 2)."""

from datetime import date
from decimal import Decimal
from hashlib import sha256
import importlib.util
import os
from pathlib import Path
import shutil
import threading
from uuid import uuid4

from fastapi.testclient import TestClient
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb
import pytest

from app.api import operations as api_operations
from app.api import system as api_system
from app.config import settings as app_settings
from app.db import connection
from app.main import app


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database/migrations"
SPEC = importlib.util.spec_from_file_location("phase2_migrate", ROOT / "scripts/migrate.py")
assert SPEC is not None and SPEC.loader is not None
migrate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(migrate)

HISTORICAL_001_006 = {
    "001_create_tables.sql": "87a25b4b7e599b97ff8287cbb9a8fd3bd8b03fd2f69183413c326f68f5e22d2e",
    "002_base_constraints.sql": "f4c21fb71e981af80362c87d950290b30cb790ddd735fcf9d385cf88586b835a",
    "003_review_schema_alignment.sql": "adfa9d39263619c259e5ac3aca9cd0f651eb841a5eca86a2bff5137c6f99aae2",
    "004_install_business_objects.sql": "842e725b89b29f2e310aaf6404e3dbef484ee5b26293d947f9aedc69a433db2e",
    "005_nonempty_identifiers.sql": "853ef06faaa69952b14cbdb0128b057c34dd8e3a20c806fb30c4cf6cb59cddc6",
    "006_numeric_domain_validation.sql": "94a0da321ff61cca674197e199dc434c9b23793272e8ca4121e04b4562d93081",
}

WHITESPACE_INPUTS = [
    "",
    "   ",
    "\t\n",
    "\u0085",
    "\u00a0",
    "\u2007",
    "\u202f",
    " \t\n\u0085\u00a0\u2007\u202f ",
]

VALID_TEXT_INPUTS = [
    "Hợp lệ",
    "  Hợp lệ  ",
]

REQUIRED_TEXT_COLUMNS = [
    ("chi_nhanh", "ten_cn"),
    ("chi_nhanh", "dia_chi_cn"),
    ("chi_nhanh", "sdt_cn"),
    ("nhan_vien", "ho_ten"),
    ("nhan_vien", "sdt_nv"),
    ("nhan_vien", "email_nv"),
    ("nhan_vien", "chuc_vu"),
    ("nha_cung_cap", "ten_ncc"),
    ("nha_cung_cap", "sdt_ncc"),
    ("nha_cung_cap", "dia_chi_ncc"),
    ("nguyen_lieu", "ten_nl"),
    ("nguyen_lieu", "don_vi_tinh"),
    ("san_pham", "ten_mon"),
    ("san_pham", "kich_co"),
    ("phan_cong", "nhiem_vu"),
]


def _run_migrations(url: str, migrations_dir: Path) -> None:
    previous_dir = migrate.MIGRATIONS
    previous_url = os.environ.get("DATABASE_URL")
    migrate.MIGRATIONS = migrations_dir
    os.environ["DATABASE_URL"] = url
    try:
        migrate.main()
    finally:
        migrate.MIGRATIONS = previous_dir
        if previous_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_url


@pytest.fixture
def phase2_db(database_url):
    schema_name = "phase2_" + uuid4().hex
    url = make_conninfo(database_url, options=f"-csearch_path={schema_name}")
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        try:
            _run_migrations(url, MIGRATIONS)
            yield url
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))


@pytest.fixture
def seeded_conn(phase2_db):
    with psycopg.connect(phase2_db) as conn:
        conn.execute(
            """INSERT INTO chi_nhanh
               (ma_cn, ten_cn, dia_chi_cn, sdt_cn, ngay_khai_truong, trang_thai_cn, ma_nv_phu_trach)
               VALUES ('CN1', 'Chi nhánh 1', '123 Đường A', '0900000001',
                       DATE '2026-01-10', 'HOAT_DONG', 'NV1')"""
        )
        conn.execute(
            """INSERT INTO nhan_vien
               (ma_nv, ho_ten, sdt_nv, email_nv, ngay_vao_lam, trang_thai_nv,
                chuc_vu, luong_ca_nhan, ma_cn)
               VALUES ('NV1', 'Nguyễn Văn A', '0900000002', 'a@example.test',
                       DATE '2026-01-05', 'DANG_LAM', 'Quản lý', 10000000, 'CN1')"""
        )
        conn.execute(
            """INSERT INTO nhan_vien_quyen (ma_nv, quyen_thao_tac)
               VALUES ('NV1', 'SELL'), ('NV1', 'NHAP_HANG')"""
        )
        conn.execute(
            """INSERT INTO phan_cong
               (ma_nv, so_pc, ngay_lam, gio_bat_dau, gio_ket_thuc, nhiem_vu, ma_cn)
               VALUES ('NV1', 1, DATE '2026-01-15', TIME '08:00', TIME '12:00', 'Bán hàng', 'CN1')"""
        )
        conn.execute(
            """INSERT INTO nha_cung_cap
               (ma_ncc, ten_ncc, sdt_ncc, email_ncc, dia_chi_ncc, trang_thai_ncc)
               VALUES ('NCC1', 'Nhà cung cấp 1', '0900000003', 'ncc@example.test', '456 Đường B', 'HOP_TAC')"""
        )
        conn.execute(
            """INSERT INTO nguyen_lieu
               (ma_nl, ten_nl, don_vi_tinh, cach_bao_quan, trang_thai_nl)
               VALUES ('NL1', 'Trà đen', 'g', 'Khô ráo', 'DANG_DUNG')"""
        )
        conn.execute(
            """INSERT INTO san_pham
               (ma_sp, ten_mon, kich_co, loai_sp, mo_ta_sp, trang_thai_sp, gia_ban)
               VALUES ('SP1', 'Trà sữa', 'M', 'DO_UONG', 'Ngon', 'DANG_BAN', 35000)"""
        )
        conn.execute("INSERT INTO cong_thuc (ma_sp, ma_nl, dinh_luong) VALUES ('SP1', 'NL1', 10)")
        conn.execute(
            """INSERT INTO don_hang
               (ma_don, thoi_diem_tao, so_phuc_vu, kenh_ban, trang_thai_don, ma_cn, ma_nv_lap)
               VALUES ('DH1', TIMESTAMPTZ '2026-01-15 10:00:00+07', 1, 'TAI_CHO', 'NHAP', 'CN1', 'NV1')"""
        )
        conn.commit()
        yield conn


# --- F01: Table-level discount integrity ---


@pytest.mark.parametrize("discount_type,value", [
    ("PHAN_TRAM", Decimal("101")),
    ("PHAN_TRAM", Decimal("-1")),
    ("KHONG_GIAM", Decimal("1")),
])
def test_f01_direct_dml_rejects_invalid_discount(seeded_conn, discount_type, value):
    with pytest.raises(psycopg.errors.CheckViolation), seeded_conn.transaction():
        seeded_conn.execute(
            """INSERT INTO don_hang
               (ma_don, thoi_diem_tao, so_phuc_vu, kenh_ban, trang_thai_don,
                loai_giam, gia_tri_giam, ma_cn, ma_nv_lap)
               VALUES ('DH_BAD', now(), 2, 'TAI_CHO', 'NHAP', %s, %s, 'CN1', 'NV1')""",
            (discount_type, value),
        )
    with pytest.raises(psycopg.errors.CheckViolation), seeded_conn.transaction():
        seeded_conn.execute(
            "UPDATE don_hang SET loai_giam=%s, gia_tri_giam=%s WHERE ma_don='DH1'",
            (discount_type, value),
        )


@pytest.mark.parametrize("discount_type,value", [
    ("PHAN_TRAM", Decimal("100")),
    ("PHAN_TRAM", Decimal("0")),
    ("KHONG_GIAM", Decimal("0")),
    ("SO_TIEN", Decimal("200")),
])
def test_f01_direct_dml_accepts_valid_discount(seeded_conn, discount_type, value):
    seeded_conn.execute(
        "UPDATE don_hang SET loai_giam=%s, gia_tri_giam=%s WHERE ma_don='DH1'",
        (discount_type, value),
    )
    row = seeded_conn.execute(
        "SELECT loai_giam, gia_tri_giam FROM don_hang WHERE ma_don='DH1'"
    ).fetchone()
    assert row == (discount_type, value.quantize(Decimal("0.01")))


# --- F02: Required nonempty text ---


def _insert_for_table(conn, table: str, column: str, value: str | None) -> None:
    if table == "chi_nhanh":
        vals = {"ten_cn": "CN2", "dia_chi_cn": "Addr2", "sdt_cn": "0901"}
        vals[column] = value
        conn.execute(
            """INSERT INTO nhan_vien
               (ma_nv, ho_ten, sdt_nv, email_nv, ngay_vao_lam, trang_thai_nv, chuc_vu, luong_ca_nhan, ma_cn)
               VALUES ('NV_CN2', 'NV CN2', '0999', 'nvcn2@example.test', DATE '2026-01-01', 'DANG_LAM', 'QL', 100, 'CN2')"""
        )
        conn.execute(
            """INSERT INTO chi_nhanh
               (ma_cn, ten_cn, dia_chi_cn, sdt_cn, ngay_khai_truong, trang_thai_cn, ma_nv_phu_trach)
               VALUES ('CN2', %s, %s, %s, DATE '2026-01-01', 'HOAT_DONG', 'NV_CN2')""",
            (vals["ten_cn"], vals["dia_chi_cn"], vals["sdt_cn"]),
        )
    elif table == "nhan_vien":
        vals = {"ho_ten": "NV2", "sdt_nv": "0902", "email_nv": "nv2@example.test", "chuc_vu": "NV"}
        vals[column] = value
        conn.execute(
            """INSERT INTO nhan_vien
               (ma_nv, ho_ten, sdt_nv, email_nv, ngay_vao_lam, trang_thai_nv, chuc_vu, luong_ca_nhan, ma_cn)
               VALUES ('NV2', %s, %s, %s, DATE '2026-01-01', 'DANG_LAM', %s, 100, 'CN1')""",
            (vals["ho_ten"], vals["sdt_nv"], vals["email_nv"], vals["chuc_vu"]),
        )
    elif table == "nha_cung_cap":
        vals = {"ten_ncc": "NCC2", "sdt_ncc": "0903", "dia_chi_ncc": "Addr2"}
        vals[column] = value
        conn.execute(
            """INSERT INTO nha_cung_cap
               (ma_ncc, ten_ncc, sdt_ncc, email_ncc, dia_chi_ncc, trang_thai_ncc)
               VALUES ('NCC2', %s, %s, NULL, %s, 'HOP_TAC')""",
            (vals["ten_ncc"], vals["sdt_ncc"], vals["dia_chi_ncc"]),
        )
    elif table == "nguyen_lieu":
        vals = {"ten_nl": "NL2", "don_vi_tinh": "ml"}
        vals[column] = value
        conn.execute(
            """INSERT INTO nguyen_lieu
               (ma_nl, ten_nl, don_vi_tinh, cach_bao_quan, trang_thai_nl)
               VALUES ('NL2', %s, %s, NULL, 'DANG_DUNG')""",
            (vals["ten_nl"], vals["don_vi_tinh"]),
        )
    elif table == "san_pham":
        vals = {"ten_mon": "SP2", "kich_co": "L"}
        vals[column] = value
        conn.execute(
            """INSERT INTO san_pham
               (ma_sp, ten_mon, kich_co, loai_sp, mo_ta_sp, trang_thai_sp, gia_ban)
               VALUES ('SP2', %s, %s, 'DO_UONG', NULL, 'DANG_BAN', 30000)""",
            (vals["ten_mon"], vals["kich_co"]),
        )
    elif table == "phan_cong":
        conn.execute(
            """INSERT INTO phan_cong
               (ma_nv, so_pc, ngay_lam, gio_bat_dau, gio_ket_thuc, nhiem_vu, ma_cn)
               VALUES ('NV1', 2, DATE '2026-01-16', TIME '08:00', TIME '12:00', %s, 'CN1')""",
            (value,),
        )


def _pk_where(table: str) -> str:
    return {
        "chi_nhanh": "ma_cn = 'CN1'",
        "nhan_vien": "ma_nv = 'NV1'",
        "nha_cung_cap": "ma_ncc = 'NCC1'",
        "nguyen_lieu": "ma_nl = 'NL1'",
        "san_pham": "ma_sp = 'SP1'",
        "phan_cong": "ma_nv = 'NV1' AND so_pc = 1",
    }[table]


@pytest.mark.parametrize("table,column", REQUIRED_TEXT_COLUMNS)
@pytest.mark.parametrize("bad_value", WHITESPACE_INPUTS)
def test_f02_rejects_whitespace_on_insert_and_update(seeded_conn, table, column, bad_value):
    with pytest.raises(psycopg.errors.CheckViolation), seeded_conn.transaction():
        _insert_for_table(seeded_conn, table, column, bad_value)
    with pytest.raises(psycopg.errors.CheckViolation), seeded_conn.transaction():
        seeded_conn.execute(
            sql.SQL("UPDATE {} SET {} = %s WHERE " + _pk_where(table)).format(
                sql.Identifier(table), sql.Identifier(column)
            ),
            (bad_value,),
        )


@pytest.mark.parametrize("table,column", REQUIRED_TEXT_COLUMNS)
def test_f02_rejects_null_and_accepts_valid_vietnamese_text(seeded_conn, table, column):
    with pytest.raises(psycopg.errors.NotNullViolation), seeded_conn.transaction():
        seeded_conn.execute(
            sql.SQL("UPDATE {} SET {} = NULL WHERE " + _pk_where(table)).format(
                sql.Identifier(table), sql.Identifier(column)
            )
        )
    for valid in VALID_TEXT_INPUTS:
        with seeded_conn.transaction():
            seeded_conn.execute(
                sql.SQL("UPDATE {} SET {} = %s WHERE " + _pk_where(table)).format(
                    sql.Identifier(table), sql.Identifier(column)
                ),
                (valid,),
            )
            got = seeded_conn.execute(
                sql.SQL("SELECT {} FROM {} WHERE " + _pk_where(table)).format(
                    sql.Identifier(column), sql.Identifier(table)
                )
            ).fetchone()[0]
            assert got == valid


def test_f02_runtime_operations_enforce_nonempty_text(seeded_conn):
    with pytest.raises(psycopg.errors.CheckViolation), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_employee(%s)",
            (Jsonb({"employee_id": "NV1", "name": "\u00a0\u202f"}),),
        )
    with pytest.raises(psycopg.errors.CheckViolation), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_branch(%s)",
            (Jsonb({"branch_id": "CN1", "address": "\u2007  "}),),
        )
    with pytest.raises(psycopg.errors.CheckViolation), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_assignment(%s)",
            (Jsonb({"employee_id": "NV1", "assignment_no": 1, "task": "\t\u0085"}),),
        )
    with pytest.raises(psycopg.errors.CheckViolation), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_inventory_save_supplier(%s)",
            (Jsonb({"supplier_id": "NCC1", "name": "   "}),),
        )
    with pytest.raises(psycopg.errors.CheckViolation), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_inventory_save_ingredient(%s)",
            (Jsonb({"ingredient_id": "NL1", "name": "\u00a0"}),),
        )
    with pytest.raises(psycopg.errors.CheckViolation), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_inventory_save_product(%s)",
            (Jsonb({"product_id": "SP_NEW", "name": "   ", "size": "M", "type": "DO_UONG", "status": "DANG_BAN", "price": 10000}),),
        )


# --- F03: Employment, opening and assignment chronology ---


def test_f03_assignment_chronology_rules(seeded_conn):
    # Setup CN2 opened on 2026-01-20 with manager NV2 started 2026-01-01 (hired before branch opened)
    seeded_conn.execute(
        "SELECT * FROM fn_hr_save_branch(%s)",
        (Jsonb({
            "branch_id": "CN2", "name": "Chi nhánh 2", "address": "Addr2", "phone": "0909",
            "opened_on": "2026-01-20", "status": "HOAT_DONG",
            "manager": {
                "employee_id": "NV2", "name": "QL 2", "phone": "0908", "email": "ql2@example.test",
                "start_date": "2026-01-01", "status": "DANG_LAM", "role": "QL",
                "salary": 12000000, "branch_id": "CN2", "manager_id": None,
            },
        }),),
    )

    # Assignment before employee start_date (NV1 started 2026-01-05)
    with pytest.raises(psycopg.errors.RaiseException, match="Ngày làm việc không được trước ngày vào làm"), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_assignment(%s)",
            (Jsonb({
                "employee_id": "NV1", "work_date": "2026-01-04",
                "start_time": "08:00", "end_time": "12:00", "task": "Ca sớm", "branch_id": "CN1",
            }),),
        )

    # Assignment before branch opened_on (CN1 opened 2026-01-10, NV1 started 2026-01-05)
    with pytest.raises(psycopg.errors.RaiseException, match="Ngày làm việc không được trước ngày khai trương chi nhánh"), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_assignment(%s)",
            (Jsonb({
                "employee_id": "NV1", "work_date": "2026-01-09",
                "start_time": "08:00", "end_time": "12:00", "task": "Ca trước khai trương", "branch_id": "CN1",
            }),),
        )

    # Boundary date: work_date == opened_on == 2026-01-10 and NV2 boundary start_date == 2026-01-01 -> CN2 opened 2026-01-20
    row = seeded_conn.execute(
        "SELECT * FROM fn_hr_save_assignment(%s)",
        (Jsonb({
            "employee_id": "NV1", "work_date": "2026-01-10",
            "start_time": "08:00", "end_time": "12:00", "task": "Ngày khai trương", "branch_id": "CN1",
        }),),
    ).fetchone()
    assert row is not None

    # Future assignment & cross-branch assignment valid
    future = seeded_conn.execute(
        "SELECT * FROM fn_hr_save_assignment(%s)",
        (Jsonb({
            "employee_id": "NV1", "work_date": "2099-05-01",
            "start_time": "08:00", "end_time": "12:00", "task": "Tăng cường CN2", "branch_id": "CN2",
        }),),
    ).fetchone()
    assert future is not None

    # Partial update: update only work_date to invalid
    with pytest.raises(psycopg.errors.RaiseException, match="Ngày làm việc không được trước ngày khai trương chi nhánh"), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_assignment(%s)",
            (Jsonb({"employee_id": "NV1", "assignment_no": 1, "work_date": "2026-01-08"}),),
        )

    # Partial update: update only branch_id to CN2 (opened 2026-01-20) while assignment 1 has work_date 2026-01-15
    with pytest.raises(psycopg.errors.RaiseException, match="Ngày làm việc không được trước ngày khai trương chi nhánh"), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_assignment(%s)",
            (Jsonb({"employee_id": "NV1", "assignment_no": 1, "branch_id": "CN2"}),),
        )

    # Partial update without dates succeeds
    updated = seeded_conn.execute(
        "SELECT * FROM fn_hr_save_assignment(%s)",
        (Jsonb({"employee_id": "NV1", "assignment_no": 1, "task": "Thu ngân"}),),
    ).fetchone()
    assert updated[5] == "Thu ngân"


def test_f03_save_employee_and_branch_chronology_protection(seeded_conn):
    # Create receipt on 2026-01-15
    seeded_conn.execute(
        """INSERT INTO phieu_nhap (so_phieu, thoi_diem_nhap, ma_ncc, ma_cn, ma_nv_nhan)
           VALUES ('PN1', TIMESTAMPTZ '2026-01-15 09:00:00+07', 'NCC1', 'CN1', 'NV1')"""
    )

    # Moving employee start_date after assignment (2026-01-15) rejects
    with pytest.raises(psycopg.errors.RaiseException), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_employee(%s)",
            (Jsonb({"employee_id": "NV1", "start_date": "2026-01-16"}),),
        )

    # Delete assignment so only order/receipt remain, then test order & receipt check
    seeded_conn.execute("DELETE FROM phan_cong WHERE ma_nv='NV1'")
    with pytest.raises(psycopg.errors.RaiseException), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_employee(%s)",
            (Jsonb({"employee_id": "NV1", "start_date": "2026-01-16"}),),
        )
    # Remove order, only receipt remains
    seeded_conn.execute("DELETE FROM don_hang WHERE ma_don='DH1'")
    with pytest.raises(psycopg.errors.RaiseException), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_employee(%s)",
            (Jsonb({"employee_id": "NV1", "start_date": "2026-01-16"}),),
        )
    # Earlier start_date is allowed
    res = seeded_conn.execute(
        "SELECT start_date FROM fn_hr_save_employee(%s)",
        (Jsonb({"employee_id": "NV1", "start_date": "2026-01-01"}),),
    ).fetchone()
    assert res == (date(2026, 1, 1),)

    # Moving branch opened_on after receipt (2026-01-15) rejects
    with pytest.raises(psycopg.errors.RaiseException), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_branch(%s)",
            (Jsonb({"branch_id": "CN1", "opened_on": "2026-01-16"}),),
        )
    # Earlier opened_on is allowed
    bres = seeded_conn.execute(
        "SELECT opened_on FROM fn_hr_save_branch(%s)",
        (Jsonb({"branch_id": "CN1", "opened_on": "2026-01-02"}),),
    ).fetchone()
    assert bres == (date(2026, 1, 2),)


def test_f03_branch_opened_on_update_preserves_existing_assignment(seeded_conn):
    branch_before = seeded_conn.execute(
        "SELECT * FROM chi_nhanh WHERE ma_cn='CN1'"
    ).fetchone()
    assignment_before = seeded_conn.execute(
        "SELECT * FROM phan_cong WHERE ma_nv='NV1' AND so_pc=1"
    ).fetchone()

    with pytest.raises(
        psycopg.errors.RaiseException,
        match="Ngày khai trương mới làm vô hiệu phân công tại chi nhánh",
    ), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_branch(%s)",
            (Jsonb({"branch_id": "CN1", "opened_on": "2026-01-16"}),),
        )

    assert seeded_conn.execute(
        "SELECT * FROM chi_nhanh WHERE ma_cn='CN1'"
    ).fetchone() == branch_before
    assert seeded_conn.execute(
        "SELECT * FROM phan_cong WHERE ma_nv='NV1' AND so_pc=1"
    ).fetchone() == assignment_before


def test_f03_branch_opened_on_update_preserves_existing_order(seeded_conn):
    # Loại phân công khỏi fixture để kiểm tra đúng nhánh bảo vệ đơn hàng.
    seeded_conn.execute("DELETE FROM phan_cong WHERE ma_nv='NV1'")
    assert seeded_conn.execute(
        "SELECT count(*) FROM phan_cong WHERE ma_cn='CN1'"
    ).fetchone() == (0,)
    branch_before = seeded_conn.execute(
        "SELECT * FROM chi_nhanh WHERE ma_cn='CN1'"
    ).fetchone()
    order_before = seeded_conn.execute(
        "SELECT * FROM don_hang WHERE ma_don='DH1'"
    ).fetchone()

    with pytest.raises(
        psycopg.errors.RaiseException,
        match="Ngày khai trương mới làm vô hiệu đơn hàng tại chi nhánh",
    ), seeded_conn.transaction():
        seeded_conn.execute(
            "SELECT * FROM fn_hr_save_branch(%s)",
            (Jsonb({"branch_id": "CN1", "opened_on": "2026-01-16"}),),
        )

    assert seeded_conn.execute(
        "SELECT * FROM chi_nhanh WHERE ma_cn='CN1'"
    ).fetchone() == branch_before
    assert seeded_conn.execute(
        "SELECT * FROM don_hang WHERE ma_don='DH1'"
    ).fetchone() == order_before


def test_f03_permission_reason_codes_and_vn_timezone_boundary(seeded_conn):
    # Before employee start_date (2026-01-05)
    assert seeded_conn.execute(
        "SELECT allowed, reason_code FROM fn_check_employee_permission('NV1', 'SELL', 'CN1', TIMESTAMPTZ '2026-01-04 23:59:59+07')"
    ).fetchone() == (False, "EMPLOYEE_NOT_STARTED")

    # After start_date (2026-01-05) but before branch opened_on (2026-01-10)
    assert seeded_conn.execute(
        "SELECT allowed, reason_code FROM fn_check_employee_permission('NV1', 'SELL', 'CN1', TIMESTAMPTZ '2026-01-09 23:59:59+07')"
    ).fetchone() == (False, "BRANCH_NOT_OPENED")

    # VN date boundary vs UTC: 2026-01-09 17:30:00Z == 2026-01-10 00:30:00+07 (opened_on!)
    # No assignment at 00:30, so should pass BRANCH_NOT_OPENED and return NO_ACTIVE_ASSIGNMENT
    assert seeded_conn.execute(
        "SELECT allowed, reason_code FROM fn_check_employee_permission('NV1', 'SELL', 'CN1', TIMESTAMPTZ '2026-01-09 17:30:00+00')"
    ).fetchone() == (False, "NO_ACTIVE_ASSIGNMENT")

    # Valid assignment: 2026-01-15 08:00..12:00
    assert seeded_conn.execute(
        "SELECT allowed, reason_code FROM fn_check_employee_permission('NV1', 'SELL', 'CN1', TIMESTAMPTZ '2026-01-15 08:00:00+07')"
    ).fetchone() == (True, None)

    # End of shift (half-open [start, end))
    assert seeded_conn.execute(
        "SELECT allowed, reason_code FROM fn_check_employee_permission('NV1', 'SELL', 'CN1', TIMESTAMPTZ '2026-01-15 12:00:00+07')"
    ).fetchone() == (False, "NO_ACTIVE_ASSIGNMENT")

    # Missing permission
    assert seeded_conn.execute(
        "SELECT allowed, reason_code FROM fn_check_employee_permission('NV1', 'OTHER', 'CN1', TIMESTAMPTZ '2026-01-15 09:00:00+07')"
    ).fetchone() == (False, "PERMISSION_DENIED")


def test_f03_concurrent_hr_date_change_and_assignment_serialization(phase2_db):
    with psycopg.connect(phase2_db) as setup:
        setup.execute(
            """INSERT INTO chi_nhanh
               (ma_cn, ten_cn, dia_chi_cn, sdt_cn, ngay_khai_truong, trang_thai_cn, ma_nv_phu_trach)
               VALUES ('CN_C', 'CN Concurrency', 'Addr', '0900', DATE '2026-01-01', 'HOAT_DONG', 'NV_C')"""
        )
        setup.execute(
            """INSERT INTO nhan_vien
               (ma_nv, ho_ten, sdt_nv, email_nv, ngay_vao_lam, trang_thai_nv, chuc_vu, luong_ca_nhan, ma_cn)
               VALUES ('NV_C', 'NV Concurrency', '0900', 'c@example.test', DATE '2026-01-01', 'DANG_LAM', 'NV', 100, 'CN_C')"""
        )
        setup.commit()

    # Connection 1 moves employee start_date to 2026-02-01 and holds lock until observed waiting
    c1 = psycopg.connect(phase2_db)
    c2 = psycopg.connect(phase2_db)
    observer = psycopg.connect(phase2_db, autocommit=True)
    try:
        c1.execute("SET statement_timeout = '5s'")
        c2.execute("SET statement_timeout = '5s'")
        c1.execute("SELECT * FROM fn_hr_save_employee(%s)", (Jsonb({"employee_id": "NV_C", "start_date": "2026-02-01"}),))
        c2_pid = c2.execute("SELECT pg_backend_pid()").fetchone()[0]

        result = {}
        def run_c2():
            try:
                c2.execute(
                    "SELECT * FROM fn_hr_save_assignment(%s)",
                    (Jsonb({
                        "employee_id": "NV_C", "work_date": "2026-01-15",
                        "start_time": "08:00", "end_time": "12:00", "task": "Ca 1", "branch_id": "CN_C",
                    }),),
                )
                c2.commit()
                result["status"] = "committed"
            except Exception as exc:
                c2.rollback()
                result["error"] = exc

        t = threading.Thread(target=run_c2)
        t.start()

        # Observe lock wait in pg_stat_activity without arbitrary sleep
        waited = False
        for _ in range(100):
            row = observer.execute(
                "SELECT wait_event_type FROM pg_stat_activity WHERE pid = %s", (c2_pid,)
            ).fetchone()
            if row and row[0] == "Lock":
                waited = True
                break
        assert waited, "Connection 2 must wait on HR table lock held by Connection 1"

        c1.commit()
        t.join(timeout=5)
        assert not t.is_alive()
        assert isinstance(result.get("error"), psycopg.errors.RaiseException)

        with psycopg.connect(phase2_db) as check:
            assert check.execute("SELECT count(*) FROM phan_cong WHERE ma_nv='NV_C'").fetchone()[0] == 0
    finally:
        c1.close()
        c2.close()
        observer.close()


# --- F04: Reversed date ranges ---


@pytest.mark.parametrize("op_id", [
    "analytics.dashboard",
    "analytics.revenue",
    "analytics.top_products",
    "analytics.inventory_flow",
    "sales.list_orders",
    "inventory.list_receipts",
])
def test_f04_api_rejects_reversed_date_range_and_accepts_valid(phase2_db, monkeypatch, op_id):
    patched = app_settings.__class__(database_url=phase2_db, app_mode="database")
    monkeypatch.setattr(connection, "settings", patched)
    monkeypatch.setattr(api_operations, "settings", patched)
    monkeypatch.setattr(api_system, "settings", patched)
    client = TestClient(app)

    bad_params = {"date_from": "2026-02-10", "date_to": "2026-02-01"}
    if op_id == "analytics.revenue":
        bad_params["group_by"] = "day"
    res = client.post(f"/api/operations/{op_id}", json={"params": bad_params})
    assert res.status_code == 422
    assert res.json()["detail"] == {
        "code": "INVALID_PARAMETERS",
        "message": "Ngày bắt đầu không được sau ngày kết thúc",
        "fields": ["date_from", "date_to"],
    }

    same_params = {"date_from": "2026-02-01", "date_to": "2026-02-01"}
    if op_id == "analytics.revenue":
        same_params["group_by"] = "day"
    assert client.post(f"/api/operations/{op_id}", json={"params": same_params}).status_code == 200

    valid_params = {"date_from": "2026-02-01", "date_to": "2026-02-10"}
    if op_id == "analytics.revenue":
        valid_params["group_by"] = "day"
    assert client.post(f"/api/operations/{op_id}", json={"params": valid_params}).status_code == 200

    if op_id != "analytics.revenue":
        assert client.post(f"/api/operations/{op_id}", json={"params": {"date_from": "2026-02-01"}}).status_code == 200
        assert client.post(f"/api/operations/{op_id}", json={"params": {}}).status_code == 200
    else:
        assert client.post(f"/api/operations/{op_id}", json={"params": {"group_by": "day"}}).status_code == 422


def test_f04_sql_functions_reject_reversed_dates_even_on_empty_db(phase2_db):
    with psycopg.connect(phase2_db) as conn:
        for query in (
            "SELECT * FROM fn_hr_revenue(NULL, DATE '2026-02-10', DATE '2026-02-01', 'day')",
            "SELECT * FROM fn_hr_top_products(NULL, DATE '2026-02-10', DATE '2026-02-01')",
            "SELECT * FROM fn_calculate_inventory(NULL, DATE '2026-02-10', DATE '2026-02-01')",
        ):
            with pytest.raises(psycopg.errors.RaiseException, match="Ngày bắt đầu không được sau ngày kết thúc"), conn.transaction():
                conn.execute(query)


# --- Migration 007 lifecycle, rollback, replay, readiness ---


def test_007_upgrade_replay_and_historical_digests(database_url, tmp_path):
    schema_name = "phase2_upgrade_" + uuid4().hex
    url = make_conninfo(database_url, options=f"-csearch_path={schema_name}")
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        try:
            dir_006 = tmp_path / "m006"
            dir_006.mkdir()
            for f in sorted(MIGRATIONS.glob("00[1-6]_*.sql")):
                shutil.copyfile(f, dir_006 / f.name)
            _run_migrations(url, dir_006)
            with psycopg.connect(url) as conn:
                conn.execute("INSERT INTO nguyen_lieu VALUES ('KEEP','Giữ lại','g',NULL,'DANG_DUNG')")
                assert conn.execute("SELECT nextval('seq_sales_order_id')").fetchone() == (1,)

            _run_migrations(url, MIGRATIONS)
            with psycopg.connect(url) as conn:
                history = conn.execute("SELECT name, checksum, applied_at FROM schema_migrations ORDER BY name").fetchall()
                assert len(history) == 8
                for name, digest in HISTORICAL_001_006.items():
                    assert sha256((MIGRATIONS / name).read_bytes()).hexdigest() == digest
                assert conn.execute("SELECT ten_nl FROM nguyen_lieu WHERE ma_nl='KEEP'").fetchone() == ("Giữ lại",)
                assert conn.execute("SELECT last_value, is_called FROM seq_sales_order_id").fetchone() == (1, True)

            _run_migrations(url, MIGRATIONS)
            with psycopg.connect(url) as conn:
                assert conn.execute("SELECT name, checksum, applied_at FROM schema_migrations ORDER BY name").fetchall() == history
                assert conn.execute("SELECT nextval('seq_sales_order_id')").fetchone() == (2,)
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))


@pytest.mark.parametrize("violation_sql", [
    "UPDATE don_hang SET loai_giam='PHAN_TRAM', gia_tri_giam=101 WHERE ma_don='DH_BAD'",
    "UPDATE nguyen_lieu SET ten_nl='   ' WHERE ma_nl='NL_BAD'",
    "INSERT INTO phan_cong VALUES ('NV_BAD', 1, DATE '2026-01-01', TIME '08:00', TIME '12:00', 'Ca', 'CN_BAD')",
    "UPDATE don_hang SET thoi_diem_tao = TIMESTAMPTZ '2026-01-01 10:00:00+07' WHERE ma_don='DH_BAD'",
])
def test_007_rollback_on_preflight_violation(database_url, tmp_path, violation_sql):
    schema_name = "phase2_rollback_" + uuid4().hex
    url = make_conninfo(database_url, options=f"-csearch_path={schema_name}")
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        try:
            dir_006 = tmp_path / "m006"
            dir_006.mkdir()
            for f in sorted(MIGRATIONS.glob("00[1-6]_*.sql")):
                shutil.copyfile(f, dir_006 / f.name)
            _run_migrations(url, dir_006)
            with psycopg.connect(url) as conn:
                conn.execute("INSERT INTO chi_nhanh VALUES ('CN_BAD','CN','Addr','090',DATE '2026-01-10','HOAT_DONG','NV_BAD')")
                conn.execute("INSERT INTO nhan_vien VALUES ('NV_BAD','NV','090','e@t',DATE '2026-01-05','DANG_LAM','NV',100,'CN_BAD')")
                conn.execute("INSERT INTO nguyen_lieu VALUES ('NL_BAD','Trà','g',NULL,'DANG_DUNG')")
                conn.execute("INSERT INTO don_hang (ma_don,thoi_diem_tao,so_phuc_vu,kenh_ban,trang_thai_don,ma_cn,ma_nv_lap) VALUES ('DH_BAD',TIMESTAMPTZ '2026-01-15 10:00+07',1,'TAI_CHO','NHAP','CN_BAD','NV_BAD')")
                conn.execute(violation_sql)
                conn.commit()
                fn_before = conn.execute(
                    "SELECT proname, prosrc FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname=%s ORDER BY proname",
                    (schema_name,),
                ).fetchall()

            with pytest.raises(psycopg.errors.RaiseException):
                _run_migrations(url, MIGRATIONS)

            with psycopg.connect(url) as conn:
                names = [r[0] for r in conn.execute("SELECT name FROM schema_migrations ORDER BY name").fetchall()]
                assert len(names) == 6
                assert "007_integrity_and_date_validation.sql" not in names
                fn_after = conn.execute(
                    "SELECT proname, prosrc FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname=%s ORDER BY proname",
                    (schema_name,),
                ).fetchall()
                assert fn_after == fn_before
                assert conn.execute(
                    "SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace WHERE n.nspname=%s AND c.conname='ck_don_hang_percentage_range'",
                    (schema_name,),
                ).fetchone()[0] == 0
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))


def test_readiness_checks_007_constraints_and_checksum(phase2_db, monkeypatch):
    patched = app_settings.__class__(database_url=phase2_db, app_mode="database")
    monkeypatch.setattr(connection, "settings", patched)
    monkeypatch.setattr(api_system, "settings", patched)
    client = TestClient(app)
    assert client.get("/ready").status_code == 200

    # Tamper checksum
    with psycopg.connect(phase2_db) as conn:
        conn.execute("UPDATE schema_migrations SET checksum='bad' WHERE name='007_integrity_and_date_validation.sql'")
        conn.commit()
        assert client.get("/ready").status_code == 503
        conn.execute(
            "UPDATE schema_migrations SET checksum=%s WHERE name='007_integrity_and_date_validation.sql'",
            (sha256((MIGRATIONS / "007_integrity_and_date_validation.sql").read_bytes()).hexdigest(),),
        )
        conn.commit()

    # Drop a text CHECK
    with psycopg.connect(phase2_db) as conn:
        conn.execute("ALTER TABLE phan_cong DROP CONSTRAINT ck_phan_cong_nhiem_vu_nonempty")
        conn.commit()
        assert client.get("/ready").status_code == 503
        # Add same name with wrong expression
        conn.execute("ALTER TABLE phan_cong ADD CONSTRAINT ck_phan_cong_nhiem_vu_nonempty CHECK (nhiem_vu <> '')")
        conn.commit()
        assert client.get("/ready").status_code == 503
        conn.execute("ALTER TABLE phan_cong DROP CONSTRAINT ck_phan_cong_nhiem_vu_nonempty")
        # Add NOT VALID constraint
        conn.execute("ALTER TABLE phan_cong ADD CONSTRAINT ck_phan_cong_nhiem_vu_nonempty CHECK (nhiem_vu ~ U&'[^[:space:]\\0085\\00A0\\2007\\202F]') NOT VALID")
        conn.commit()
        assert client.get("/ready").status_code == 503
        conn.execute("ALTER TABLE phan_cong VALIDATE CONSTRAINT ck_phan_cong_nhiem_vu_nonempty")
        conn.commit()
        assert client.get("/ready").status_code == 200

    # Drop a discount CHECK
    with psycopg.connect(phase2_db) as conn:
        conn.execute("ALTER TABLE don_hang DROP CONSTRAINT ck_don_hang_percentage_range")
        conn.commit()
        assert client.get("/ready").status_code == 503
        # Constraint with same name on wrong table does not satisfy don_hang check
        conn.execute("ALTER TABLE chi_nhanh ADD CONSTRAINT ck_don_hang_percentage_range CHECK (true)")
        conn.commit()
        assert client.get("/ready").status_code == 503
        conn.execute("ALTER TABLE chi_nhanh DROP CONSTRAINT ck_don_hang_percentage_range")
        conn.execute("ALTER TABLE don_hang ADD CONSTRAINT ck_don_hang_percentage_range CHECK (loai_giam <> 'PHAN_TRAM' OR gia_tri_giam <= 100)")
        conn.commit()
        assert client.get("/ready").status_code == 200

    # Missing 007 row in schema_migrations
    with psycopg.connect(phase2_db) as conn:
        conn.execute("DELETE FROM schema_migrations WHERE name='007_integrity_and_date_validation.sql'")
        conn.commit()
        res = client.get("/ready")
        assert res.status_code == 503
        assert res.json()["detail"]["code"] == "BUSINESS_SCHEMA_INCOMPLETE"
