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
