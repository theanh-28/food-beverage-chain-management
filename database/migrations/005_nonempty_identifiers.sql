-- B01: mã định danh phải có ít nhất một ký tự không phải whitespace.
-- C.UTF-8 không xếp U+0085, U+00A0, U+2007, U+202F vào [[:space:]].
-- Giữ khóa trong suốt preflight và ADD CONSTRAINT để dữ liệu không đổi giữa hai bước.
LOCK TABLE chi_nhanh, nhan_vien, nha_cung_cap, nguyen_lieu, san_pham,
    phieu_nhap, don_hang, nhan_vien_quyen IN ACCESS EXCLUSIVE MODE;

DO $$
DECLARE
    target record;
    invalid_count bigint;
    whitespace_pattern text := U&'[^[:space:]\0085\00A0\2007\202F]';
BEGIN
    FOR target IN
        SELECT * FROM (VALUES
            ('chi_nhanh', 'ma_cn'),
            ('nhan_vien', 'ma_nv'),
            ('nha_cung_cap', 'ma_ncc'),
            ('nguyen_lieu', 'ma_nl'),
            ('san_pham', 'ma_sp'),
            ('phieu_nhap', 'so_phieu'),
            ('don_hang', 'ma_don'),
            ('nhan_vien_quyen', 'quyen_thao_tac')
        ) AS identifiers(table_name, column_name)
    LOOP
        EXECUTE format(
            'SELECT count(*) FROM %I WHERE NOT (%I ~ %L)',
            target.table_name, target.column_name, whitespace_pattern
        ) INTO invalid_count;
        IF invalid_count > 0 THEN
            RAISE EXCEPTION 'B01: %.% has % empty/whitespace identifier(s)',
                target.table_name, target.column_name, invalid_count;
        END IF;
    END LOOP;
END;
$$;

ALTER TABLE chi_nhanh ADD CONSTRAINT ck_chi_nhanh_ma_cn_nonempty
    CHECK (ma_cn ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE nhan_vien ADD CONSTRAINT ck_nhan_vien_ma_nv_nonempty
    CHECK (ma_nv ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE nha_cung_cap ADD CONSTRAINT ck_nha_cung_cap_ma_ncc_nonempty
    CHECK (ma_ncc ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE nguyen_lieu ADD CONSTRAINT ck_nguyen_lieu_ma_nl_nonempty
    CHECK (ma_nl ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE san_pham ADD CONSTRAINT ck_san_pham_ma_sp_nonempty
    CHECK (ma_sp ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE phieu_nhap ADD CONSTRAINT ck_phieu_nhap_so_phieu_nonempty
    CHECK (so_phieu ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE don_hang ADD CONSTRAINT ck_don_hang_ma_don_nonempty
    CHECK (ma_don ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE nhan_vien_quyen ADD CONSTRAINT ck_nhan_vien_quyen_quyen_thao_tac_nonempty
    CHECK (quyen_thao_tac ~ U&'[^[:space:]\0085\00A0\2007\202F]');
