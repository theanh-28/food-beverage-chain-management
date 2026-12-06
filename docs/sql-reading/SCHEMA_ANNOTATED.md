# Đọc schema 13 bảng nghiệp vụ

Nguồn: [`001_create_tables.sql`](../../database/migrations/001_create_tables.sql),
[`003_review_schema_alignment.sql`](../../database/migrations/003_review_schema_alignment.sql) và
[`005_nonempty_identifiers.sql`](../../database/migrations/005_nonempty_identifiers.sql),
tại baseline `a7e48572036d6b97e739fa56c8981e191b3713df`.
Đây là **bản chú giải để đọc**, không phải migration thực thi. Các khối DDL dưới đây
giữ khai báo của migration 001 nhưng xuống dòng và thêm comment; phần cuối chỉ rõ
những thay đổi bắt buộc để hiểu schema sau khi chạy đủ 001–005.

## 1. Chi nhánh và nhân viên

`chi_nhanh` chứa địa điểm kinh doanh và đúng một người phụ trách. `nhan_vien`
chứa hồ sơ, chi nhánh làm việc và cấp trên tùy chọn. Hai bảng tham chiếu vòng:
chi nhánh cần người phụ trách, còn nhân viên cần chi nhánh. Vì thế FK hai chiều
đều `DEFERRABLE INITIALLY DEFERRED`: PostgreSQL kiểm tra tại cuối transaction,
cho phép tạo cặp hợp lệ trong cùng transaction; rollback cả cặp nếu một phía sai.
`UNIQUE (ma_nv_phu_trach)` không cho một nhân viên phụ trách đồng thời hai chi nhánh.

```sql
-- PK là mã chi nhánh; thông tin liên hệ và ngày khai trương luôn bắt buộc.
CREATE TABLE chi_nhanh (
  ma_cn varchar(20) PRIMARY KEY,
  ten_cn varchar(120) NOT NULL,
  dia_chi_cn text NOT NULL,
  sdt_cn varchar(20) NOT NULL,
  ngay_khai_truong date NOT NULL,
  trang_thai_cn varchar(20) NOT NULL,
  ma_nv_phu_trach varchar(20) NOT NULL UNIQUE,
  CONSTRAINT ck_chi_nhanh_status
    CHECK (trang_thai_cn IN ('HOAT_DONG','NGUNG_HOAT_DONG'))
);

-- FK tự tham chiếu cho phép không có cấp trên ở nút gốc.
CREATE TABLE nhan_vien (
  ma_nv varchar(20) PRIMARY KEY,
  ho_ten varchar(120) NOT NULL,
  sdt_nv varchar(20) NOT NULL,
  email_nv varchar(254) NOT NULL UNIQUE,
  ngay_vao_lam date NOT NULL,
  trang_thai_nv varchar(20) NOT NULL,
  chuc_vu varchar(80) NOT NULL,
  luong_ca_nhan numeric(14,2) NOT NULL CHECK (luong_ca_nhan >= 0),
  ma_cn varchar(20) NOT NULL,
  ma_nv_cap_tren varchar(20),
  CONSTRAINT ck_nhan_vien_status
    CHECK (trang_thai_nv IN ('DANG_LAM','NGUNG_LAM')),
  CONSTRAINT ck_khong_tu_quan_ly
    CHECK (ma_nv_cap_tren IS NULL OR ma_nv_cap_tren <> ma_nv),
  CONSTRAINT fk_nv_cn FOREIGN KEY (ma_cn) REFERENCES chi_nhanh(ma_cn)
    DEFERRABLE INITIALLY DEFERRED,
  CONSTRAINT fk_nv_cap_tren FOREIGN KEY (ma_nv_cap_tren) REFERENCES nhan_vien(ma_nv)
    DEFERRABLE INITIALLY DEFERRED
);

-- Thêm sau khi cả hai bảng đã tồn tại để giải quyết vòng tham chiếu.
ALTER TABLE chi_nhanh ADD CONSTRAINT fk_cn_phu_trach
  FOREIGN KEY (ma_nv_phu_trach) REFERENCES nhan_vien(ma_nv)
  DEFERRABLE INITIALLY DEFERRED;
```

`ck_khong_tu_quan_ly` chỉ chặn một người trỏ trực tiếp đến chính mình. Chu trình
nhiều người được kiểm tra thêm trong function HR. Email **không còn UNIQUE trong
schema cuối**: migration 003 bỏ constraint `nhan_vien_email_nv_key` vì email không
phải khóa ứng viên theo đặc tả.

## 2. Danh mục nhà cung cấp, nguyên liệu và sản phẩm

Các mã là PK; trạng thái được CHECK bằng tập giá trị, còn `numeric(14,2)` bảo
toàn giá tiền thập phân. `don_vi_tinh` của từng nguyên liệu phải đi cùng số lượng
khi tổng hợp tồn kho; không cộng trực tiếp g và ml thành một đại lượng vật lý.

```sql
CREATE TABLE nha_cung_cap (
  ma_ncc varchar(20) PRIMARY KEY,
  ten_ncc varchar(160) NOT NULL,
  sdt_ncc varchar(20) NOT NULL,
  email_ncc varchar(254),
  dia_chi_ncc text NOT NULL,
  trang_thai_ncc varchar(20) NOT NULL,
  CONSTRAINT ck_ncc_status
    CHECK (trang_thai_ncc IN ('HOP_TAC','NGUNG_HOP_TAC'))
);

CREATE TABLE nguyen_lieu (
  ma_nl varchar(20) PRIMARY KEY,
  ten_nl varchar(160) NOT NULL,
  don_vi_tinh varchar(30) NOT NULL,
  cach_bao_quan text,
  trang_thai_nl varchar(20) NOT NULL,
  CONSTRAINT ck_nl_status
    CHECK (trang_thai_nl IN ('DANG_DUNG','NGUNG_DUNG'))
);

CREATE TABLE san_pham (
  ma_sp varchar(20) PRIMARY KEY,
  ten_mon varchar(160) NOT NULL,
  kich_co varchar(30) NOT NULL,
  loai_sp varchar(20) NOT NULL,
  mo_ta_sp text,
  trang_thai_sp varchar(20) NOT NULL,
  gia_ban numeric(14,2) NOT NULL CHECK (gia_ban >= 0),
  CONSTRAINT ck_loai_sp CHECK (loai_sp IN ('DO_UONG','DO_AN_VAT','TOPPING')),
  CONSTRAINT ck_sp_status CHECK (trang_thai_sp IN ('DANG_BAN','NGUNG_BAN'))
);
```

DDL xác định kiểu sản phẩm và miền giá; function Inventory/trigger kiểm tra thêm
công thức và bảo toàn công thức khi sản phẩm đã xuất hiện trong dòng bán.

## 3. Phiếu nhập, đơn hàng và phân công

`phieu_nhap` là header của một lần nhận hàng, dùng `timestamptz` để lưu thời điểm
thực. `don_hang` tách trạng thái xử lý khỏi trạng thái thanh toán, giữ thông tin
khách tùy kênh và giá trị giảm giá. `phan_cong` dùng khóa ghép `(ma_nv, so_pc)`:
số phân công chỉ duy nhất trong phạm vi một nhân viên.

```sql
CREATE TABLE phieu_nhap (
  so_phieu varchar(20) PRIMARY KEY,
  thoi_diem_nhap timestamptz NOT NULL,
  ghi_chu_nhap text,
  ma_ncc varchar(20) NOT NULL REFERENCES nha_cung_cap(ma_ncc),
  ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn),
  ma_nv_nhan varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv)
);

CREATE TABLE don_hang (
  ma_don varchar(20) PRIMARY KEY,
  thoi_diem_tao timestamptz NOT NULL,
  so_phuc_vu integer NOT NULL CHECK (so_phuc_vu > 0),
  kenh_ban varchar(20) NOT NULL,
  trang_thai_don varchar(20) NOT NULL,
  ten_khach varchar(120),
  sdt_khach varchar(20),
  dia_chi_nhan text,
  loai_giam varchar(20) NOT NULL DEFAULT 'KHONG_GIAM',
  gia_tri_giam numeric(14,2) NOT NULL DEFAULT 0 CHECK (gia_tri_giam >= 0),
  phuong_thuc_tt varchar(30),
  thoi_diem_tt timestamptz,
  trang_thai_tt varchar(20) NOT NULL DEFAULT 'CHUA_THANH_TOAN',
  ma_tham_chieu varchar(100),
  ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn),
  ma_nv_lap varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv),
  CONSTRAINT ck_kenh_ban CHECK (kenh_ban IN ('TAI_CHO','MANG_DI','GIAO_HANG')),
  CONSTRAINT ck_tt_don
    CHECK (trang_thai_don IN ('NHAP','DA_XAC_NHAN','DANG_CHE_BIEN','HOAN_TAT','HUY')),
  CONSTRAINT ck_loai_giam CHECK (loai_giam IN ('KHONG_GIAM','PHAN_TRAM','SO_TIEN')),
  CONSTRAINT ck_tt_payment CHECK (trang_thai_tt IN ('CHUA_THANH_TOAN','DA_THANH_TOAN'))
);

-- Đây là định nghĩa ban đầu của 001; migration 003 thay múi giờ index.
CREATE UNIQUE INDEX uq_don_hang_phuc_vu_ngay
  ON don_hang (ma_cn, ((thoi_diem_tao AT TIME ZONE 'Asia/Bangkok')::date), so_phuc_vu);

CREATE TABLE phan_cong (
  ma_nv varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv),
  so_pc integer NOT NULL CHECK (so_pc > 0),
  ngay_lam date NOT NULL,
  gio_bat_dau time NOT NULL,
  gio_ket_thuc time NOT NULL,
  nhiem_vu varchar(160) NOT NULL,
  ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn),
  PRIMARY KEY (ma_nv, so_pc),
  UNIQUE (ma_nv, ngay_lam, gio_bat_dau),
  UNIQUE (ma_nv, ngay_lam, gio_ket_thuc),
  CONSTRAINT ck_gio_phan_cong CHECK (gio_ket_thuc > gio_bat_dau)
);
```

Index số phục vụ ngăn trùng `(chi nhánh, ngày nghiệp vụ, số phục vụ)`;
function Sales còn dùng advisory lock để cấp số an toàn khi tạo đơn đồng thời.
Ngày nghiệp vụ cuối cùng là `Asia/Ho_Chi_Minh`, theo migration 003.
`ck_gio_phan_cong` chỉ yêu cầu kết thúc sau bắt đầu trong cùng ngày. Hai UNIQUE
trên giờ đầu/cuối chỉ bắt trùng mốc, không bắt được hai khoảng chồng nhau nhưng
có mốc khác nhau; function HR kiểm tra khoảng ca và chi nhánh bổ sung.
Function Sales/HR bảo vệ thông tin giao hàng, giảm giá, chuyển trạng thái, quyền
SELL và NHAP_HANG theo ca; các quy tắc ấy không thể suy ra từ CHECK đơn lẻ.

## 4. Dòng bán, quyền, chi tiết nhập, công thức và ngưỡng tồn

Các bảng liên kết dùng PK ghép để không tạo hai dòng cùng đối tượng trong cùng
phạm vi. `dong_don` dùng `(ma_don, so_dong)`; FK `(ma_don, so_dong_cha)` bảo đảm
topping tham chiếu dòng cha **trong cùng đơn**. FK không tự kiểm loại sản phẩm;
function/trigger Sales và Inventory kiểm quan hệ món chính–topping và công thức.

```sql
CREATE TABLE dong_don (
  ma_don varchar(20) NOT NULL,
  so_dong integer NOT NULL CHECK (so_dong > 0),
  ma_sp varchar(20) NOT NULL REFERENCES san_pham(ma_sp),
  so_luong integer NOT NULL CHECK (so_luong > 0),
  don_gia_chot numeric(14,2) NOT NULL CHECK (don_gia_chot >= 0),
  ghi_chu_mon text,
  so_dong_cha integer,
  PRIMARY KEY (ma_don, so_dong),
  FOREIGN KEY (ma_don) REFERENCES don_hang(ma_don),
  FOREIGN KEY (ma_don, so_dong_cha) REFERENCES dong_don(ma_don, so_dong)
);

CREATE TABLE nhan_vien_quyen (
  ma_nv varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv),
  quyen_thao_tac varchar(40) NOT NULL,
  PRIMARY KEY (ma_nv, quyen_thao_tac)
);

CREATE TABLE chi_tiet_nhap (
  so_phieu varchar(20) NOT NULL REFERENCES phieu_nhap(so_phieu),
  ma_nl varchar(20) NOT NULL REFERENCES nguyen_lieu(ma_nl),
  so_luong_nhap numeric(14,3) NOT NULL CHECK (so_luong_nhap > 0),
  don_gia_nhap numeric(14,2) NOT NULL CHECK (don_gia_nhap >= 0),
  PRIMARY KEY (so_phieu, ma_nl)
);

CREATE TABLE cong_thuc (
  ma_sp varchar(20) NOT NULL REFERENCES san_pham(ma_sp),
  ma_nl varchar(20) NOT NULL REFERENCES nguyen_lieu(ma_nl),
  dinh_luong numeric(14,3) NOT NULL CHECK (dinh_luong > 0),
  PRIMARY KEY (ma_sp, ma_nl)
);

-- Bảng này chỉ lưu ngưỡng cấu hình, không lưu số lượng tồn suy diễn.
CREATE TABLE ton (
  ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn),
  ma_nl varchar(20) NOT NULL REFERENCES nguyen_lieu(ma_nl),
  nguong_toi_thieu numeric(14,3) NOT NULL CHECK (nguong_toi_thieu >= 0),
  PRIMARY KEY (ma_cn, ma_nl)
);
```

Lượng tồn được tính từ chi tiết nhập trừ tiêu hao của đơn hoàn tất theo công
thức, bao gồm topping; lưu thêm số lượng tồn trong `ton` sẽ tạo hai nguồn số liệu
cần đồng bộ. Khi chưa có hàng `ton`, contract dùng ngưỡng mặc định 0.

## 5. Thay đổi sau migration 001 và schema cuối

- Migration 002 chỉ ghi `COMMENT ON TABLE chi_nhanh` để liên kết tên logic;
  các constraint nền nằm trong DDL của migration 001.
- Migration 003 bỏ `UNIQUE (email_nv)` và tạo lại index số phục vụ theo
  `Asia/Ho_Chi_Minh`. Do đó **không dùng** email UNIQUE hoặc múi giờ Bangkok
  trong mô tả schema cuối.
- Migration 004 cài view/function/sequence/trigger của ba module. Runner sở hữu
  transaction; migration khóa `dong_don, cong_thuc` trước preflight để ngăn dữ
  liệu bán/công thức thay đổi giữa kiểm tra và cài object. Nếu collision tên hoặc
  dữ liệu lịch sử không hợp lệ, exception làm rollback toàn migration.
- Migration 005 khóa tám bảng trong `ACCESS EXCLUSIVE`, preflight đếm mã rỗng
  hoặc chỉ có whitespace, rồi thêm tám CHECK. Khóa kéo dài đến hết transaction
  để dữ liệu không đổi giữa kiểm tra và `ADD CONSTRAINT`. Nếu có mã lỗi,
  exception rollback, không tự sửa dữ liệu. CHECK áp dụng cho `chi_nhanh.ma_cn`,
  `nhan_vien.ma_nv`, `nha_cung_cap.ma_ncc`, `nguyen_lieu.ma_nl`, `san_pham.ma_sp`,
  `phieu_nhap.so_phieu`, `don_hang.ma_don`, `nhan_vien_quyen.quyen_thao_tac`.
  Biểu thức chấp nhận ít nhất một ký tự không thuộc tập whitespace, gồm cả các
  ký tự Unicode mà lớp POSIX `[:space:]` trong `C.UTF-8` chưa bao phủ.

Các DDL sau là **phần chênh lệch** để chuyển cách đọc 001 thành schema cuối.
Chúng đã được migration 003/005 thực thi; không chạy lại từ tài liệu:

```sql
-- 003: email vẫn NOT NULL nhưng không còn UNIQUE.
ALTER TABLE nhan_vien DROP CONSTRAINT IF EXISTS nhan_vien_email_nv_key;
DROP INDEX IF EXISTS uq_don_hang_phuc_vu_ngay;
CREATE UNIQUE INDEX uq_don_hang_phuc_vu_ngay
    ON don_hang (
        ma_cn,
        ((thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date),
        so_phuc_vu
    );

-- 005: tám CHECK được cài sau preflight và khóa bảng; biểu thức giống source.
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
```

Các migration 001–005 là lịch sử bất biến: `scripts/migrate.py` so SHA-256 của
file với lịch sử đã áp dụng. Không chạy code block trong tài liệu như migration.
