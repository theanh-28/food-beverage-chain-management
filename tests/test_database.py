"""Kiểm schema nền: số bảng, miền giá, email và index ngày nghiệp vụ."""

import psycopg

def test_foundation_has_13_business_tables(database_url):
    expected = {"chi_nhanh", "nhan_vien", "nhan_vien_quyen", "phan_cong", "nha_cung_cap", "phieu_nhap", "chi_tiet_nhap", "nguyen_lieu", "san_pham", "cong_thuc", "ton", "don_hang", "dong_don"}
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
        assert expected <= {row[0] for row in cur.fetchall()}

def test_numeric_check_rejects_negative_price(database_url):
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute("SAVEPOINT invalid_price")
        try:
            cur.execute("INSERT INTO san_pham VALUES ('TEST_BAD','x','CHUAN','DO_UONG',NULL,'DANG_BAN',-1)")
        except psycopg.errors.CheckViolation:
            cur.execute("ROLLBACK TO SAVEPOINT invalid_price")
        else:
            raise AssertionError("negative price was accepted")


def test_email_is_not_a_candidate_key(database_url):
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_constraint WHERE conname = 'nhan_vien_email_nv_key'")
        assert cur.fetchone() is None


def test_service_number_index_uses_ho_chi_minh(database_url):
    with psycopg.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT indexdef FROM pg_indexes WHERE indexname = 'uq_don_hang_phuc_vu_ngay'")
        assert "Asia/Ho_Chi_Minh" in cur.fetchone()[0]
