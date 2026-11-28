CREATE TABLE chi_nhanh (
  ma_cn varchar(20) PRIMARY KEY, ten_cn varchar(120) NOT NULL, dia_chi_cn text NOT NULL,
  sdt_cn varchar(20) NOT NULL, ngay_khai_truong date NOT NULL, trang_thai_cn varchar(20) NOT NULL,
  ma_nv_phu_trach varchar(20) NOT NULL UNIQUE,
  CONSTRAINT ck_chi_nhanh_status CHECK (trang_thai_cn IN ('HOAT_DONG','NGUNG_HOAT_DONG'))
);
CREATE TABLE nhan_vien (
  ma_nv varchar(20) PRIMARY KEY, ho_ten varchar(120) NOT NULL, sdt_nv varchar(20) NOT NULL,
  email_nv varchar(254) NOT NULL UNIQUE, ngay_vao_lam date NOT NULL, trang_thai_nv varchar(20) NOT NULL,
  chuc_vu varchar(80) NOT NULL, luong_ca_nhan numeric(14,2) NOT NULL CHECK (luong_ca_nhan >= 0),
  ma_cn varchar(20) NOT NULL, ma_nv_cap_tren varchar(20),
  CONSTRAINT ck_nhan_vien_status CHECK (trang_thai_nv IN ('DANG_LAM','NGUNG_LAM')),
  CONSTRAINT ck_khong_tu_quan_ly CHECK (ma_nv_cap_tren IS NULL OR ma_nv_cap_tren <> ma_nv),
  CONSTRAINT fk_nv_cn FOREIGN KEY (ma_cn) REFERENCES chi_nhanh(ma_cn) DEFERRABLE INITIALLY DEFERRED,
  CONSTRAINT fk_nv_cap_tren FOREIGN KEY (ma_nv_cap_tren) REFERENCES nhan_vien(ma_nv) DEFERRABLE INITIALLY DEFERRED
);
ALTER TABLE chi_nhanh ADD CONSTRAINT fk_cn_phu_trach FOREIGN KEY (ma_nv_phu_trach)
  REFERENCES nhan_vien(ma_nv) DEFERRABLE INITIALLY DEFERRED;
CREATE TABLE nha_cung_cap (
  ma_ncc varchar(20) PRIMARY KEY, ten_ncc varchar(160) NOT NULL, sdt_ncc varchar(20) NOT NULL,
  email_ncc varchar(254), dia_chi_ncc text NOT NULL, trang_thai_ncc varchar(20) NOT NULL,
  CONSTRAINT ck_ncc_status CHECK (trang_thai_ncc IN ('HOP_TAC','NGUNG_HOP_TAC'))
);
CREATE TABLE nguyen_lieu (
  ma_nl varchar(20) PRIMARY KEY, ten_nl varchar(160) NOT NULL, don_vi_tinh varchar(30) NOT NULL,
  cach_bao_quan text, trang_thai_nl varchar(20) NOT NULL,
  CONSTRAINT ck_nl_status CHECK (trang_thai_nl IN ('DANG_DUNG','NGUNG_DUNG'))
);
CREATE TABLE san_pham (
  ma_sp varchar(20) PRIMARY KEY, ten_mon varchar(160) NOT NULL, kich_co varchar(30) NOT NULL,
  loai_sp varchar(20) NOT NULL, mo_ta_sp text, trang_thai_sp varchar(20) NOT NULL,
  gia_ban numeric(14,2) NOT NULL CHECK (gia_ban >= 0),
  CONSTRAINT ck_loai_sp CHECK (loai_sp IN ('DO_UONG','DO_AN_VAT','TOPPING')),
  CONSTRAINT ck_sp_status CHECK (trang_thai_sp IN ('DANG_BAN','NGUNG_BAN'))
);
CREATE TABLE phieu_nhap (
  so_phieu varchar(20) PRIMARY KEY, thoi_diem_nhap timestamptz NOT NULL, ghi_chu_nhap text,
  ma_ncc varchar(20) NOT NULL REFERENCES nha_cung_cap(ma_ncc), ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn),
  ma_nv_nhan varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv)
);
CREATE TABLE don_hang (
  ma_don varchar(20) PRIMARY KEY, thoi_diem_tao timestamptz NOT NULL, so_phuc_vu integer NOT NULL CHECK (so_phuc_vu > 0),
  kenh_ban varchar(20) NOT NULL, trang_thai_don varchar(20) NOT NULL, ten_khach varchar(120), sdt_khach varchar(20), dia_chi_nhan text,
  loai_giam varchar(20) NOT NULL DEFAULT 'KHONG_GIAM', gia_tri_giam numeric(14,2) NOT NULL DEFAULT 0 CHECK (gia_tri_giam >= 0),
  phuong_thuc_tt varchar(30), thoi_diem_tt timestamptz, trang_thai_tt varchar(20) NOT NULL DEFAULT 'CHUA_THANH_TOAN', ma_tham_chieu varchar(100),
  ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn), ma_nv_lap varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv),
  CONSTRAINT ck_kenh_ban CHECK (kenh_ban IN ('TAI_CHO','MANG_DI','GIAO_HANG')),
  CONSTRAINT ck_tt_don CHECK (trang_thai_don IN ('NHAP','DA_XAC_NHAN','DANG_CHE_BIEN','HOAN_TAT','HUY')),
  CONSTRAINT ck_loai_giam CHECK (loai_giam IN ('KHONG_GIAM','PHAN_TRAM','SO_TIEN')),
  CONSTRAINT ck_tt_payment CHECK (trang_thai_tt IN ('CHUA_THANH_TOAN','DA_THANH_TOAN'))
);
CREATE UNIQUE INDEX uq_don_hang_phuc_vu_ngay ON don_hang (ma_cn, ((thoi_diem_tao AT TIME ZONE 'Asia/Bangkok')::date), so_phuc_vu);
CREATE TABLE phan_cong (
  ma_nv varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv), so_pc integer NOT NULL CHECK (so_pc > 0), ngay_lam date NOT NULL,
  gio_bat_dau time NOT NULL, gio_ket_thuc time NOT NULL, nhiem_vu varchar(160) NOT NULL, ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn),
  PRIMARY KEY (ma_nv, so_pc), UNIQUE (ma_nv, ngay_lam, gio_bat_dau), UNIQUE (ma_nv, ngay_lam, gio_ket_thuc),
  CONSTRAINT ck_gio_phan_cong CHECK (gio_ket_thuc > gio_bat_dau)
);
CREATE TABLE dong_don (
  ma_don varchar(20) NOT NULL, so_dong integer NOT NULL CHECK (so_dong > 0), ma_sp varchar(20) NOT NULL REFERENCES san_pham(ma_sp),
  so_luong integer NOT NULL CHECK (so_luong > 0), don_gia_chot numeric(14,2) NOT NULL CHECK (don_gia_chot >= 0), ghi_chu_mon text, so_dong_cha integer,
  PRIMARY KEY (ma_don, so_dong), FOREIGN KEY (ma_don) REFERENCES don_hang(ma_don),
  FOREIGN KEY (ma_don, so_dong_cha) REFERENCES dong_don(ma_don, so_dong)
);
CREATE TABLE nhan_vien_quyen (ma_nv varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv), quyen_thao_tac varchar(40) NOT NULL, PRIMARY KEY (ma_nv, quyen_thao_tac));
CREATE TABLE chi_tiet_nhap (so_phieu varchar(20) NOT NULL REFERENCES phieu_nhap(so_phieu), ma_nl varchar(20) NOT NULL REFERENCES nguyen_lieu(ma_nl), so_luong_nhap numeric(14,3) NOT NULL CHECK (so_luong_nhap > 0), don_gia_nhap numeric(14,2) NOT NULL CHECK (don_gia_nhap >= 0), PRIMARY KEY (so_phieu, ma_nl));
CREATE TABLE cong_thuc (ma_sp varchar(20) NOT NULL REFERENCES san_pham(ma_sp), ma_nl varchar(20) NOT NULL REFERENCES nguyen_lieu(ma_nl), dinh_luong numeric(14,3) NOT NULL CHECK (dinh_luong > 0), PRIMARY KEY (ma_sp, ma_nl));
CREATE TABLE ton (ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn), ma_nl varchar(20) NOT NULL REFERENCES nguyen_lieu(ma_nl), nguong_toi_thieu numeric(14,3) NOT NULL CHECK (nguong_toi_thieu >= 0), PRIMARY KEY (ma_cn, ma_nl));
