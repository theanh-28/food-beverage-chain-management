"""Kiểm tra miền numeric trên schema cài bằng migration thật."""

from decimal import Decimal
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import shutil
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database/migrations"
HISTORICAL_DIGESTS = {
    "001_create_tables.sql": "87a25b4b7e599b97ff8287cbb9a8fd3bd8b03fd2f69183413c326f68f5e22d2e",
    "002_base_constraints.sql": "f4c21fb71e981af80362c87d950290b30cb790ddd735fcf9d385cf88586b835a",
    "003_review_schema_alignment.sql": "adfa9d39263619c259e5ac3aca9cd0f651eb841a5eca86a2bff5137c6f99aae2",
    "004_install_business_objects.sql": "842e725b89b29f2e310aaf6404e3dbef484ee5b26293d947f9aedc69a433db2e",
    "005_nonempty_identifiers.sql": "853ef06faaa69952b14cbdb0128b057c34dd8e3a20c806fb30c4cf6cb59cddc6",
}
SPEC = importlib.util.spec_from_file_location("numeric_migrate", ROOT / "scripts/migrate.py")
assert SPEC is not None and SPEC.loader is not None
migrate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(migrate)


@pytest.fixture
def numeric_database(database_url):
    schema_name = "numeric_domain_" + uuid4().hex
    url = make_conninfo(database_url, options=f"-csearch_path={schema_name}")
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        try:
            previous = os.environ.get("DATABASE_URL")
            os.environ["DATABASE_URL"] = url
            try:
                migrate.main()
            finally:
                if previous is None:
                    os.environ.pop("DATABASE_URL", None)
                else:
                    os.environ["DATABASE_URL"] = previous
            yield url
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))


@pytest.fixture
def numeric_conn(numeric_database):
    with psycopg.connect(numeric_database) as conn:
        conn.execute(
            """INSERT INTO chi_nhanh
               (ma_cn, ten_cn, dia_chi_cn, sdt_cn, ngay_khai_truong, trang_thai_cn, ma_nv_phu_trach)
               VALUES ('CN_NUM', 'Chi nhánh thử', 'Địa chỉ thử', '0912345678',
                       DATE '2026-01-01', 'HOAT_DONG', 'NV_BASE')"""
        )
        conn.execute(
            """INSERT INTO nhan_vien
               (ma_nv, ho_ten, sdt_nv, email_nv, ngay_vao_lam, trang_thai_nv,
                chuc_vu, luong_ca_nhan, ma_cn)
               VALUES ('NV_BASE', 'Nhân viên thử', '0912345678', 'base@example.test',
                       DATE '2026-01-01', 'DANG_LAM', 'NV', 100, 'CN_NUM')"""
        )
        conn.execute(
            """INSERT INTO don_hang
               (ma_don, thoi_diem_tao, so_phuc_vu, kenh_ban, trang_thai_don, ma_cn, ma_nv_lap)
               VALUES ('DON_NUM', now(), 1, 'MANG_DI', 'NHAP', 'CN_NUM', 'NV_BASE')"""
        )
        try:
            yield conn
        finally:
            conn.rollback()


def test_negative_salary_before_coercion(numeric_conn):
    payload = {"employee_id": "NV_BASE", "salary": -0.001}
    with pytest.raises(psycopg.errors.RaiseException), numeric_conn.transaction():
        numeric_conn.execute("SELECT * FROM fn_hr_save_employee(%s)", (Jsonb(payload),))
    assert numeric_conn.execute(
        "SELECT luong_ca_nhan FROM nhan_vien WHERE ma_nv='NV_BASE'"
    ).fetchone()[0] == Decimal("100.00")


def test_percentage_over_100_before_coercion(numeric_conn):
    with pytest.raises(psycopg.errors.RaiseException), numeric_conn.transaction():
        numeric_conn.execute(
            "SELECT * FROM fn_sales_update_order('DON_NUM', NULL, 'PHAN_TRAM', %s, NULL)",
            (Decimal("100.001"),),
        )
    assert numeric_conn.execute(
        "SELECT loai_giam, gia_tri_giam FROM don_hang WHERE ma_don='DON_NUM'"
    ).fetchone() == ("KHONG_GIAM", Decimal("0.00"))


def employee_payload_with_exact_salary(payload):
    """Giữ token JSON number chính xác mà không đổi Decimal thành float/string."""

    salary = payload.pop("salary")
    return json.dumps(payload, ensure_ascii=False)[:-1] + f', "salary": {salary}' + "}"


@pytest.mark.parametrize("salary", ["-0.001", "-0.004", "-1"])
@pytest.mark.parametrize("creating", [False, True])
def test_salary_rejects_every_negative_input(numeric_conn, salary, creating):
    payload = {"employee_id": "NV_NEW" if creating else "NV_BASE", "salary": Decimal(salary)}
    if creating:
        payload.update(name="Nhân viên mới", phone="0900000000", email="new@example.test",
                       start_date="2026-01-01", status="DANG_LAM", role="NV", branch_id="CN_NUM")
    with pytest.raises(psycopg.errors.RaiseException), numeric_conn.transaction():
        numeric_conn.execute(
            "SELECT * FROM fn_hr_save_employee(%s::jsonb)",
            (employee_payload_with_exact_salary(payload.copy()),),
        )
    assert numeric_conn.execute(
        "SELECT luong_ca_nhan FROM nhan_vien WHERE ma_nv=%s", (payload["employee_id"],)
    ).fetchone() == (None if creating else (Decimal("100.00"),))


@pytest.mark.parametrize(("salary", "stored"), [
    ("0", "0.00"), ("100.125", "100.13"), ("999999999999.99", "999999999999.99"),
])
@pytest.mark.parametrize("creating", [False, True])
def test_salary_accepts_domain_and_preserves_rounding(numeric_conn, salary, stored, creating):
    payload = {"employee_id": "NV_NEW" if creating else "NV_BASE", "salary": Decimal(salary)}
    if creating:
        payload.update(name="Nhân viên mới", phone="0900000000", email="new@example.test",
                       start_date="2026-01-01", status="DANG_LAM", role="NV", branch_id="CN_NUM")
    numeric_conn.execute(
        "SELECT * FROM fn_hr_save_employee(%s::jsonb)",
        (employee_payload_with_exact_salary(payload.copy()),),
    )
    assert numeric_conn.execute(
        "SELECT luong_ca_nhan FROM nhan_vien WHERE ma_nv=%s", (payload["employee_id"],)
    ).fetchone() == (Decimal(stored),)


@pytest.mark.parametrize("salary", ["1000000000000.00", "wrong", None])
@pytest.mark.parametrize("creating", [False, True])
def test_salary_rejects_overflow_type_and_null(numeric_conn, salary, creating):
    payload = {"employee_id": "NV_NEW" if creating else "NV_BASE", "salary": salary}
    if creating:
        payload.update(name="Nhân viên mới", phone="0900000000", email="new@example.test",
                       start_date="2026-01-01", status="DANG_LAM", role="NV", branch_id="CN_NUM")
    if salary == "1000000000000.00":
        parameter = employee_payload_with_exact_salary(payload.copy())
    else:
        parameter = Jsonb(payload)
    with pytest.raises(psycopg.Error), numeric_conn.transaction():
        numeric_conn.execute(
            "SELECT * FROM fn_hr_save_employee(%s::jsonb)", (parameter,),
        )
    assert numeric_conn.execute(
        "SELECT luong_ca_nhan FROM nhan_vien WHERE ma_nv='NV_BASE'"
    ).fetchone() == (Decimal("100.00"),)
    assert numeric_conn.execute(
        "SELECT count(*) FROM nhan_vien WHERE ma_nv='NV_NEW'"
    ).fetchone() == (0,)


def test_salary_omission_preserves_existing_value(numeric_conn):
    numeric_conn.execute(
        "SELECT * FROM fn_hr_save_employee(%s)",
        (Jsonb({"employee_id": "NV_BASE", "name": "Tên mới"}),),
    )
    assert numeric_conn.execute(
        "SELECT ho_ten, luong_ca_nhan FROM nhan_vien WHERE ma_nv='NV_BASE'"
    ).fetchone() == ("Tên mới", Decimal("100.00"))


def update_discount(conn, discount_type=None, value=None, channel=None):
    return conn.execute(
        "SELECT * FROM fn_sales_update_order('DON_NUM', %s, %s, %s, NULL)",
        (channel, discount_type, Decimal(value) if value is not None else None),
    ).fetchone()


@pytest.mark.parametrize(("discount_type", "value", "stored"), [
    ("PHAN_TRAM", "100", "100.00"), ("PHAN_TRAM", "99.999", "100.00"),
    ("PHAN_TRAM", "0", "0.00"),
])
def test_percentage_accepts_bounds_and_rounding(numeric_conn, discount_type, value, stored):
    update_discount(numeric_conn, discount_type, value)
    assert numeric_conn.execute(
        "SELECT loai_giam, gia_tri_giam FROM don_hang WHERE ma_don='DON_NUM'"
    ).fetchone() == (discount_type, Decimal(stored))


@pytest.mark.parametrize(("discount_type", "value", "initial_type", "initial_value"), [
    ("PHAN_TRAM", "100.001", None, None),
    ("PHAN_TRAM", "100.004", None, None),
    ("PHAN_TRAM", "101", None, None),
    ("PHAN_TRAM", "-0.001", None, None),
    (None, "100.001", "PHAN_TRAM", "10"),
    ("PHAN_TRAM", None, "SO_TIEN", "101"),
    ("KHONG_GIAM", "0.001", None, None),
])
def test_discount_rejects_raw_out_of_domain_and_preserves_order(
    numeric_conn, discount_type, value, initial_type, initial_value,
):
    if initial_type is not None:
        update_discount(numeric_conn, initial_type, initial_value)
    before = numeric_conn.execute("SELECT * FROM don_hang WHERE ma_don='DON_NUM'").fetchone()
    with pytest.raises(psycopg.errors.RaiseException), numeric_conn.transaction():
        update_discount(numeric_conn, discount_type, value, "TAI_CHO")
    assert numeric_conn.execute("SELECT * FROM don_hang WHERE ma_don='DON_NUM'").fetchone() == before


def test_discount_type_only_and_omitted_discount(numeric_conn):
    update_discount(numeric_conn, "SO_TIEN", "25")
    update_discount(numeric_conn, "KHONG_GIAM")
    assert numeric_conn.execute(
        "SELECT loai_giam, gia_tri_giam FROM don_hang WHERE ma_don='DON_NUM'"
    ).fetchone() == ("KHONG_GIAM", Decimal("0.00"))
    update_discount(numeric_conn, channel="TAI_CHO")
    assert numeric_conn.execute(
        "SELECT loai_giam, gia_tri_giam FROM don_hang WHERE ma_don='DON_NUM'"
    ).fetchone() == ("KHONG_GIAM", Decimal("0.00"))


def test_amount_discount_still_caps_at_merchandise_amount(numeric_conn):
    numeric_conn.execute(
        "INSERT INTO nguyen_lieu VALUES ('NL_NUM','Nguyên liệu','g',NULL,'DANG_DUNG')"
    )
    numeric_conn.execute(
        "INSERT INTO san_pham VALUES ('SP_NUM','Sản phẩm','M','DO_UONG',NULL,'DANG_BAN',100)"
    )
    numeric_conn.execute("INSERT INTO cong_thuc VALUES ('SP_NUM','NL_NUM',1)")
    numeric_conn.execute(
        "INSERT INTO dong_don VALUES ('DON_NUM',1,'SP_NUM',1,100,NULL,NULL)"
    )
    result = update_discount(numeric_conn, "SO_TIEN", "200")
    assert result[-2:] == (Decimal("100.00"), Decimal("0.00"))
    assert numeric_conn.execute(
        "SELECT gia_tri_giam FROM don_hang WHERE ma_don='DON_NUM'"
    ).fetchone() == (Decimal("200.00"),)


def test_paid_order_still_rejects_mutation(numeric_conn):
    numeric_conn.execute(
        "UPDATE don_hang SET trang_thai_tt='DA_THANH_TOAN' WHERE ma_don='DON_NUM'"
    )
    before = numeric_conn.execute("SELECT * FROM don_hang WHERE ma_don='DON_NUM'").fetchone()
    with pytest.raises(psycopg.errors.RaiseException), numeric_conn.transaction():
        update_discount(numeric_conn, "PHAN_TRAM", "20")
    assert numeric_conn.execute("SELECT * FROM don_hang WHERE ma_don='DON_NUM'").fetchone() == before


def test_006_upgrade_and_replay_keep_data_and_checksums(database_url, tmp_path):
    schema_name = "numeric_upgrade_" + uuid4().hex
    url = make_conninfo(database_url, options=f"-csearch_path={schema_name}")
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        try:
            old_dir = tmp_path / "old_migrations"
            old_dir.mkdir()
            for source in sorted(MIGRATIONS.glob("00[1-5]_*.sql")):
                shutil.copyfile(source, old_dir / source.name)
            previous_dir = migrate.MIGRATIONS
            migrate.MIGRATIONS = old_dir
            old_url = os.environ.get("DATABASE_URL")
            os.environ["DATABASE_URL"] = url
            dir_006 = tmp_path / "m006"
            dir_006.mkdir()
            for source in sorted(MIGRATIONS.glob("00[1-6]_*.sql")):
                shutil.copyfile(source, dir_006 / source.name)
            try:
                migrate.main()
                with psycopg.connect(url) as conn:
                    conn.execute("INSERT INTO nguyen_lieu VALUES ('KEEP','Keep','g',NULL,'DANG_DUNG')")
                    assert conn.execute("SELECT nextval('seq_sales_order_id')").fetchone() == (1,)
                migrate.MIGRATIONS = dir_006
                migrate.main()
                with psycopg.connect(url) as conn:
                    before = conn.execute(
                        "SELECT name, checksum, applied_at FROM schema_migrations ORDER BY name"
                    ).fetchall()
                    assert len(before) == 6
                    assert conn.execute("SELECT ten_nl FROM nguyen_lieu WHERE ma_nl='KEEP'").fetchone() == ("Keep",)
                    assert all(digest == sha256((MIGRATIONS / name).read_bytes()).hexdigest()
                               for name, digest, _ in before)
                    assert conn.execute(
                        "SELECT last_value, is_called FROM seq_sales_order_id"
                    ).fetchone() == (1, True)
                migrate.main()
                with psycopg.connect(url) as conn:
                    assert conn.execute(
                        "SELECT name, checksum, applied_at FROM schema_migrations ORDER BY name"
                    ).fetchall() == before
                    assert conn.execute("SELECT ten_nl FROM nguyen_lieu WHERE ma_nl='KEEP'").fetchone() == ("Keep",)
                    assert conn.execute("SELECT nextval('seq_sales_order_id')").fetchone() == (2,)
            finally:
                migrate.MIGRATIONS = previous_dir
                if old_url is None:
                    os.environ.pop("DATABASE_URL", None)
                else:
                    os.environ["DATABASE_URL"] = old_url
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))


def test_historical_migrations_keep_reviewed_bytes():
    for name, expected in HISTORICAL_DIGESTS.items():
        assert sha256((MIGRATIONS / name).read_bytes()).hexdigest() == expected
