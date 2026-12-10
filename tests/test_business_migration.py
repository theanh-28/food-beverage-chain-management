"""Bảo vệ cài mới/nâng cấp migration, parity object và rollback khi preflight lỗi."""

from hashlib import sha256
import importlib.util
from pathlib import Path
import shutil
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database/migrations"
MIGRATION_004 = MIGRATIONS / "004_install_business_objects.sql"
MIGRATION_005 = MIGRATIONS / "005_nonempty_identifiers.sql"
MIGRATION_006 = MIGRATIONS / "006_numeric_domain_validation.sql"
MIGRATION_007 = MIGRATIONS / "007_integrity_and_date_validation.sql"
MIGRATION_008 = MIGRATIONS / "008_sales_confirmation_integrity.sql"

MIGRATE_SPEC = importlib.util.spec_from_file_location("migration_runner", ROOT / "scripts/migrate.py")
assert MIGRATE_SPEC is not None and MIGRATE_SPEC.loader is not None
migrate = importlib.util.module_from_spec(MIGRATE_SPEC)
MIGRATE_SPEC.loader.exec_module(migrate)

FUNCTIONS = {
    "fn_check_employee_permission", "fn_hr_validate_object", "fn_hr_save_employee",
    "fn_hr_save_branch", "fn_hr_save_assignment", "fn_hr_save_permissions",
    "fn_hr_top_products", "fn_hr_revenue", "fn_inventory_check_amount",
    "fn_inventory_validate", "fn_inventory_save_product", "fn_inventory_save_ingredient",
    "fn_inventory_save_supplier", "fn_inventory_lines", "fn_inventory_save_recipe",
    "fn_inventory_require_recipe", "fn_inventory_create_receipt", "fn_calculate_inventory",
    "fn_inventory_set_threshold", "fn_calculate_order_totals", "fn_sales_require_permission",
    "fn_sales_validate_customer", "fn_sales_create_draft", "fn_sales_add_line",
    "fn_sales_update_line", "fn_sales_delete_line", "fn_sales_update_order",
    "fn_sales_confirm_order", "fn_sales_pay_order", "fn_sales_change_status",
}
VIEWS = {
    "vw_hr_employee", "vw_hr_branch", "vw_hr_assignment", "vw_hr_paid_orders",
    "vw_inventory_product", "vw_inventory_ingredient", "vw_inventory_supplier",
    "vw_inventory_receipt", "vw_inventory_receipt_lines", "vw_inventory_stock",
}
SEQUENCES = {"seq_inventory_receipt", "seq_sales_order_id"}
TRIGGERS = {"trg_inventory_require_recipe"}


@pytest.fixture
def isolated_database(database_url):
    schema_name = "business_migration_" + uuid4().hex
    url = make_conninfo(database_url, options=f"-csearch_path={schema_name}")
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name)))
        try:
            yield url, schema_name
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema_name)))


def run_migrations(url, directory=MIGRATIONS):
    previous = migrate.MIGRATIONS
    migrate.MIGRATIONS = directory
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("DATABASE_URL", url)
            migrate.main()
    finally:
        migrate.MIGRATIONS = previous


def migration_subset(tmp_path, *, include_004=False, break_004=False):
    target = tmp_path / ("broken" if break_004 else "migrations")
    target.mkdir(parents=True)
    for number in range(1, 4):
        source = next(MIGRATIONS.glob(f"{number:03d}_*.sql"))
        shutil.copyfile(source, target / source.name)
    if include_004:
        body = MIGRATION_004.read_text(encoding="utf-8")
        if break_004:
            marker = "-- END M1 HR_ANALYTICS DDL"
            body = body.replace(marker, "SELECT 1 / 0;\n\n" + marker, 1)
        (target / MIGRATION_004.name).write_text(body, encoding="utf-8", newline="\n")
    return target


def object_inventory(conn):
    functions = {
        row[0] for row in conn.execute(
            """SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
               WHERE n.nspname=current_schema()"""
        )
    }
    views = {
        row[0] for row in conn.execute(
            """SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
               WHERE n.nspname=current_schema() AND c.relkind='v'"""
        )
    }
    sequences = {
        row[0] for row in conn.execute(
            """SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
               WHERE n.nspname=current_schema() AND c.relkind='S'"""
        )
    }
    triggers = {
        row[0] for row in conn.execute(
            """SELECT t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
               JOIN pg_namespace n ON n.oid=c.relnamespace
               WHERE n.nspname=current_schema() AND NOT t.tgisinternal"""
        )
    }
    return functions, views, sequences, triggers


def assert_business_objects(conn, *, present):
    actual = object_inventory(conn)
    expected = (FUNCTIONS, VIEWS, SEQUENCES, TRIGGERS)
    for found, wanted in zip(actual, expected, strict=True):
        if present:
            assert wanted <= found
        else:
            assert wanted.isdisjoint(found)


def seed_catalog(conn):
    conn.execute("SET CONSTRAINTS ALL DEFERRED")
    conn.execute(
        """INSERT INTO chi_nhanh
           (ma_cn,ten_cn,dia_chi_cn,sdt_cn,ngay_khai_truong,trang_thai_cn,ma_nv_phu_trach)
           VALUES ('CN1','Chi nhanh 1','Ha Noi','0123','2026-01-01','HOAT_DONG','NV1')"""
    )
    conn.execute(
        """INSERT INTO nhan_vien
           (ma_nv,ho_ten,sdt_nv,email_nv,ngay_vao_lam,trang_thai_nv,chuc_vu,luong_ca_nhan,ma_cn,ma_nv_cap_tren)
           VALUES ('NV1','Nhan vien 1','0123','nv1@example.test','2026-01-01',
                   'DANG_LAM','Quan ly',100,'CN1',NULL)"""
    )
    conn.execute(
        """INSERT INTO nguyen_lieu(ma_nl,ten_nl,don_vi_tinh,trang_thai_nl)
           VALUES ('NL1','Nguyen lieu 1','g','DANG_DUNG')"""
    )
    conn.execute(
        """INSERT INTO san_pham(ma_sp,ten_mon,kich_co,loai_sp,gia_ban,trang_thai_sp)
           VALUES ('SP1','San pham 1','M','DO_UONG',15,'DANG_BAN')"""
    )
    conn.execute("INSERT INTO cong_thuc(ma_sp,ma_nl,dinh_luong) VALUES ('SP1','NL1',2)")
    conn.execute(
        """INSERT INTO nha_cung_cap(ma_ncc,ten_ncc,sdt_ncc,dia_chi_ncc,trang_thai_ncc)
           VALUES ('NCC1','Nha cung cap','0123','Ha Noi','HOP_TAC')"""
    )


def seed_permissions(conn):
    conn.execute("INSERT INTO nhan_vien_quyen VALUES ('NV1','SELL'),('NV1','NHAP_HANG')")
    conn.execute(
        """INSERT INTO phan_cong
           (ma_nv,so_pc,ngay_lam,gio_bat_dau,gio_ket_thuc,nhiem_vu,ma_cn)
           VALUES ('NV1',1,(now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,
                   '00:00','24:00','M2 migration test','CN1')"""
    )


def test_migration_ddl_matches_reviewed_module_sources():
    """Giữ parity giữa ba file object đã review và section cài đặt trong 004."""

    migration = MIGRATION_004.read_text(encoding="utf-8")
    sections = {
        "HR_ANALYTICS": ROOT / "database/modules/hr_analytics/hr_objects.sql",
        "INVENTORY": ROOT / "database/modules/inventory/inventory_objects.sql",
        "SALES": ROOT / "database/modules/sales/sales_objects.sql",
    }
    for name, source_path in sections.items():
        start = f"-- BEGIN M1 {name} DDL\n"
        end = f"\n-- END M1 {name} DDL"
        copied = migration.split(start, 1)[1].split(end, 1)[0].strip()
        source = source_path.read_text(encoding="utf-8").strip()
        if name == "SALES":
            source = source.replace(
                "CREATE SEQUENCE IF NOT EXISTS seq_sales_order_id;",
                "CREATE SEQUENCE seq_sales_order_id;",
            ).replace("CREATE OR REPLACE FUNCTION", "CREATE FUNCTION")
        assert copied == source


def test_e01_fresh_installation(isolated_database):
    url, _ = isolated_database
    run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute(
            """SELECT count(*) FROM information_schema.tables
               WHERE table_schema=current_schema() AND table_type='BASE TABLE'
                 AND table_name <> 'schema_migrations'"""
        ).fetchone() == (13,)
        assert_business_objects(conn, present=True)
        history = conn.execute(
            "SELECT name,checksum FROM schema_migrations ORDER BY name"
        ).fetchall()
        assert [row[0] for row in history] == [
            "001_create_tables.sql", "002_base_constraints.sql",
            "003_review_schema_alignment.sql", "004_install_business_objects.sql",
            "005_nonempty_identifiers.sql", "006_numeric_domain_validation.sql",
            "007_integrity_and_date_validation.sql", "008_sales_confirmation_integrity.sql",
        ]
        for path in (MIGRATION_004, MIGRATION_005, MIGRATION_006, MIGRATION_007, MIGRATION_008):
            assert next(checksum for name, checksum in history if name == path.name) == (
                sha256(path.read_bytes()).hexdigest()
            )
        for sequence in sorted(SEQUENCES):
            assert conn.execute(
                sql.SQL("SELECT last_value,is_called FROM {}").format(sql.Identifier(sequence))
            ).fetchone() == (1, False)


def test_e02_upgrade_foundation(isolated_database, tmp_path):
    url, _ = isolated_database
    foundation = migration_subset(tmp_path)
    run_migrations(url, foundation)
    with psycopg.connect(url) as conn:
        conn.execute("INSERT INTO nguyen_lieu VALUES ('KEEP','Keep','g',NULL,'DANG_DUNG')")
    run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT ten_nl FROM nguyen_lieu WHERE ma_nl='KEEP'").fetchone() == ("Keep",)
        assert conn.execute("SELECT count(*) FROM schema_migrations").fetchone() == (8,)
        assert_business_objects(conn, present=True)


def test_008_upgrade_from_007_preserves_data_and_replays(isolated_database, tmp_path):
    assert sha256(MIGRATION_007.read_bytes()).hexdigest() == (
        "32a95fa81d0a5f7722ea96793b6ee4fe64959ed5211640420f1587bcbc151a08"
    )
    url, _ = isolated_database
    through_007 = tmp_path / "through_007"
    through_007.mkdir()
    for path in sorted(MIGRATIONS.glob("00[1-7]_*.sql")):
        shutil.copyfile(path, through_007 / path.name)
    run_migrations(url, through_007)
    with psycopg.connect(url) as conn:
        conn.execute("INSERT INTO nguyen_lieu VALUES ('KEEP','Giữ lại','g',NULL,'DANG_DUNG')")
        assert conn.execute("SELECT nextval('seq_sales_order_id')").fetchone() == (1,)
        before = conn.execute(
            "SELECT name, checksum, applied_at FROM schema_migrations ORDER BY name"
        ).fetchall()
        assert len(before) == 7

    run_migrations(url)
    with psycopg.connect(url) as conn:
        after = conn.execute(
            "SELECT name, checksum, applied_at FROM schema_migrations ORDER BY name"
        ).fetchall()
        assert after[:7] == before
        assert after[-1][0:2] == (
            MIGRATION_008.name, sha256(MIGRATION_008.read_bytes()).hexdigest()
        )
        assert conn.execute(
            "SELECT ten_nl FROM nguyen_lieu WHERE ma_nl='KEEP'"
        ).fetchone() == ("Giữ lại",)
        assert conn.execute(
            "SELECT last_value, is_called FROM seq_sales_order_id"
        ).fetchone() == (1, True)
        definition = conn.execute(
            "SELECT pg_get_functiondef('fn_sales_confirm_order(text,text)'::regprocedure)"
        ).fetchone()[0]
        assert "FOR SHARE OF sp" in definition

    run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute(
            "SELECT name, checksum, applied_at FROM schema_migrations ORDER BY name"
        ).fetchall() == after


def test_e03_upgrade_with_valid_data(isolated_database, tmp_path):
    url, _ = isolated_database
    run_migrations(url, migration_subset(tmp_path))
    with psycopg.connect(url) as conn:
        seed_catalog(conn)
        seed_permissions(conn)
        conn.execute(
            """INSERT INTO don_hang
               (ma_don,thoi_diem_tao,so_phuc_vu,kenh_ban,trang_thai_don,ma_cn,ma_nv_lap)
               VALUES ('D0000000000000000002','2026-01-02 08:00+07',1,'TAI_CHO','NHAP','CN1','NV1'),
                      ('D0000000000000000010','2026-01-03 08:00+07',1,'TAI_CHO','NHAP','CN1','NV1'),
                      ('LEGACY-ORDER','2026-01-04 08:00+07',1,'TAI_CHO','NHAP','CN1','NV1')"""
        )
        conn.execute("INSERT INTO dong_don VALUES ('LEGACY-ORDER',1,'SP1',1,15,NULL,NULL)")
        conn.execute(
            """INSERT INTO phieu_nhap
               (so_phieu,thoi_diem_nhap,ma_ncc,ma_cn,ma_nv_nhan)
               VALUES ('PN2','2026-01-02 08:00+07','NCC1','CN1','NV1'),
                      ('PN9','2026-01-03 08:00+07','NCC1','CN1','NV1'),
                      ('LEGACY-RECEIPT','2026-01-04 08:00+07','NCC1','CN1','NV1')"""
        )
    run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT count(*) FROM don_hang").fetchone() == (3,)
        assert conn.execute("SELECT count(*) FROM phieu_nhap").fetchone() == (3,)
        created_order = conn.execute(
            "SELECT order_id FROM fn_sales_create_draft('CN1','NV1','TAI_CHO',NULL)"
        ).fetchone()[0]
        created_receipt = conn.execute(
            """SELECT receipt_id FROM fn_inventory_create_receipt(
                   jsonb_build_object('supplier_id','NCC1','branch_id','CN1',
                                      'employee_id','NV1','received_at',now()),
                   '[{"ingredient_id":"NL1","quantity":1,"unit_price":2}]'::jsonb)"""
        ).fetchone()[0]
        assert created_order == "D0000000000000000011"
        assert created_receipt == "PN10"
        assert conn.execute("SELECT count(*) FROM dong_don WHERE ma_don='LEGACY-ORDER'").fetchone() == (1,)


def test_e04_missing_recipe_rolls_back(isolated_database, tmp_path):
    """Preflight gặp sản phẩm đã bán thiếu công thức thì không cài object dở dang."""

    url, _ = isolated_database
    run_migrations(url, migration_subset(tmp_path))
    with psycopg.connect(url) as conn:
        seed_catalog(conn)
        conn.execute("DELETE FROM cong_thuc")
        conn.execute(
            """INSERT INTO don_hang
               (ma_don,thoi_diem_tao,so_phuc_vu,kenh_ban,trang_thai_don,ma_cn,ma_nv_lap)
               VALUES ('LEGACY','2026-01-02 08:00+07',1,'TAI_CHO','NHAP','CN1','NV1')"""
        )
        conn.execute("INSERT INTO dong_don VALUES ('LEGACY',1,'SP1',1,15,NULL,NULL)")
    with pytest.raises(psycopg.errors.RaiseException, match="without recipe: 1 row"):
        run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT count(*) FROM dong_don").fetchone() == (1,)
        assert conn.execute(
            "SELECT count(*) FROM schema_migrations WHERE name=%s", (MIGRATION_004.name,)
        ).fetchone() == (0,)
        assert_business_objects(conn, present=False)


@pytest.mark.parametrize(
    ("kind", "setup", "definition_sql"),
    [
        ("FUNCTION", "CREATE FUNCTION fn_hr_revenue() RETURNS integer LANGUAGE sql AS 'SELECT 7'",
         "SELECT pg_get_functiondef('fn_hr_revenue()'::regprocedure)"),
        ("VIEW", "CREATE VIEW vw_hr_employee AS SELECT 7 AS sentinel",
         "SELECT pg_get_viewdef('vw_hr_employee'::regclass)"),
        ("TRIGGER", """CREATE FUNCTION collision_trigger() RETURNS trigger LANGUAGE plpgsql AS
                         'BEGIN RETURN NEW; END';
                         CREATE TRIGGER trg_inventory_require_recipe BEFORE INSERT ON dong_don
                         FOR EACH ROW EXECUTE FUNCTION collision_trigger()""",
         "SELECT pg_get_triggerdef(oid) FROM pg_trigger WHERE tgname='trg_inventory_require_recipe'"),
        ("SEQUENCE", "CREATE SEQUENCE seq_sales_order_id START 77",
         "SELECT start_value FROM pg_sequences WHERE schemaname=current_schema() AND sequencename='seq_sales_order_id'"),
    ],
)
def test_e05_object_collision_preserves_existing_object(
    isolated_database, tmp_path, kind, setup, definition_sql,
):
    url, _ = isolated_database
    run_migrations(url, migration_subset(tmp_path))
    with psycopg.connect(url) as conn:
        conn.execute(setup)
        before = conn.execute(definition_sql).fetchone()[0]
    with pytest.raises(psycopg.errors.RaiseException, match=f"collision: {kind}"):
        run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute(definition_sql).fetchone()[0] == before
        assert conn.execute(
            "SELECT count(*) FROM schema_migrations WHERE name=%s", (MIGRATION_004.name,)
        ).fetchone() == (0,)


def test_e05_same_name_in_unrelated_schema_is_ignored(isolated_database):
    url, _ = isolated_database
    other_schema = "unrelated_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(other_schema)))
        try:
            conn.execute(
                sql.SQL("CREATE VIEW {}.vw_hr_employee AS SELECT 1 AS sentinel").format(
                    sql.Identifier(other_schema)
                )
            )
            run_migrations(url)
            assert_business_objects(conn, present=True)
            assert conn.execute(
                sql.SQL("SELECT sentinel FROM {}.vw_hr_employee").format(
                    sql.Identifier(other_schema)
                )
            ).fetchone() == (1,)
        finally:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(other_schema)))


def test_e06_mid_migration_failure_is_atomic(isolated_database, tmp_path):
    """Lỗi giữa migration phải rollback cả DDL và dấu vết schema_migrations."""

    url, _ = isolated_database
    run_migrations(url, migration_subset(tmp_path / "foundation"))
    broken = migration_subset(tmp_path, include_004=True, break_004=True)
    with pytest.raises(psycopg.errors.DivisionByZero):
        run_migrations(url, broken)
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT count(*) FROM schema_migrations").fetchone() == (3,)
        assert conn.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema=current_schema()") .fetchone() == (14,)
        assert_business_objects(conn, present=False)


def test_e07_replay_does_not_reset_sequences(isolated_database):
    url, _ = isolated_database
    run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT nextval('seq_sales_order_id')").fetchone() == (1,)
        assert conn.execute("SELECT nextval('seq_inventory_receipt')").fetchone() == (1,)
    before_checksum = sha256(MIGRATION_004.read_bytes()).hexdigest()
    run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT nextval('seq_sales_order_id')").fetchone() == (2,)
        assert conn.execute("SELECT nextval('seq_inventory_receipt')").fetchone() == (2,)
        assert conn.execute(
            "SELECT checksum FROM schema_migrations WHERE name=%s", (MIGRATION_004.name,)
        ).fetchone() == (before_checksum,)


@pytest.mark.parametrize(
    ("table", "column", "value", "message"),
    [
        ("don_hang", "ma_don", "D9223372036854775807", "seq_sales_order_id"),
        ("phieu_nhap", "so_phieu", "PN999999999999999999", "seq_inventory_receipt"),
    ],
)
def test_e08_exhausted_sequence_is_rejected_without_overflow(
    isolated_database, tmp_path, table, column, value, message,
):
    url, _ = isolated_database
    run_migrations(url, migration_subset(tmp_path))
    with psycopg.connect(url) as conn:
        seed_catalog(conn)
        if table == "don_hang":
            conn.execute(
                """INSERT INTO don_hang
                   (ma_don,thoi_diem_tao,so_phuc_vu,kenh_ban,trang_thai_don,ma_cn,ma_nv_lap)
                   VALUES (%s,'2026-01-02 08:00+07',1,'TAI_CHO','NHAP','CN1','NV1')""",
                (value,),
            )
        else:
            conn.execute(
                """INSERT INTO phieu_nhap
                   (so_phieu,thoi_diem_nhap,ma_ncc,ma_cn,ma_nv_nhan)
                   VALUES (%s,'2026-01-02 08:00+07','NCC1','CN1','NV1')""",
                (value,),
            )
    with pytest.raises(psycopg.errors.RaiseException, match=message):
        run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute(
            sql.SQL("SELECT count(*) FROM {} WHERE {}=%s").format(
                sql.Identifier(table), sql.Identifier(column)
            ),
            (value,),
        ).fetchone() == (1,)
        assert_business_objects(conn, present=False)


IDENTIFIERS = {
    "chi_nhanh": "ma_cn", "nhan_vien": "ma_nv", "nha_cung_cap": "ma_ncc",
    "nguyen_lieu": "ma_nl", "san_pham": "ma_sp", "phieu_nhap": "so_phieu",
    "don_hang": "ma_don", "nhan_vien_quyen": "quyen_thao_tac",
}


def test_005_upgrade_preserves_data_and_installs_all_checks(isolated_database, tmp_path):
    url, _ = isolated_database
    run_migrations(url, migration_subset(tmp_path, include_004=True))
    with psycopg.connect(url) as conn:
        seed_catalog(conn)
        seed_permissions(conn)
    run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT count(*) FROM nguyen_lieu WHERE ma_nl='NL1'").fetchone() == (1,)
        checks = set(conn.execute(
            """SELECT t.relname, c.conname FROM pg_constraint c
               JOIN pg_class t ON t.oid=c.conrelid JOIN pg_namespace n ON n.oid=t.relnamespace
               WHERE n.nspname=current_schema() AND c.contype='c' AND c.convalidated
                 AND c.conname LIKE 'ck_%_nonempty'"""
        ).fetchall())
        assert {
            (table, f"ck_{table}_{column}_nonempty")
            for table, column in IDENTIFIERS.items()
        } <= checks
        assert conn.execute("SELECT count(*) FROM schema_migrations").fetchone() == (8,)


@pytest.mark.parametrize("value", ["", "   ", "\t\n", "\u0085", "\u00a0", "\u2007", "\u202f"])
def test_005_rejects_empty_and_whitespace_identifiers(isolated_database, value):
    url, _ = isolated_database
    run_migrations(url)
    with psycopg.connect(url) as conn:
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                """INSERT INTO nguyen_lieu(ma_nl,ten_nl,don_vi_tinh,trang_thai_nl)
                   VALUES (%s,'Probe','g','DANG_DUNG')""", (value,)
            )


def test_005_rejects_blank_permission_code(isolated_database):
    url, _ = isolated_database
    run_migrations(url)
    with psycopg.connect(url) as conn:
        seed_catalog(conn)
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute("INSERT INTO nhan_vien_quyen VALUES ('NV1', '  ')")


@pytest.mark.parametrize("invalid_code", ["  ", "\u00a0"])
def test_005_rejects_invalid_existing_data_without_partial_install(isolated_database, tmp_path, invalid_code):
    """Mã cũ không hợp lệ làm rollback cả tám CHECK, không tự sửa dữ liệu."""

    url, _ = isolated_database
    run_migrations(url, migration_subset(tmp_path, include_004=True))
    with psycopg.connect(url) as conn:
        conn.execute("INSERT INTO nguyen_lieu VALUES (%s,'Legacy','g',NULL,'DANG_DUNG')", (invalid_code,))
    with pytest.raises(psycopg.errors.RaiseException, match="B01: nguyen_lieu.ma_nl has 1"):
        run_migrations(url)
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT count(*) FROM nguyen_lieu WHERE ma_nl=%s", (invalid_code,)).fetchone() == (1,)
        assert conn.execute(
            "SELECT count(*) FROM schema_migrations WHERE name=%s", (MIGRATION_005.name,)
        ).fetchone() == (0,)
        assert conn.execute(
            """SELECT count(*) FROM pg_constraint c
               JOIN pg_class t ON t.oid=c.conrelid JOIN pg_namespace n ON n.oid=t.relnamespace
               WHERE n.nspname=current_schema() AND c.conname LIKE 'ck_%_nonempty'"""
        ).fetchone() == (0,)
