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
chi nhánh cần người phụ trách, còn nhân viên cần chi nhánh. Vì thế khóa ngoại hai chiều
đều khai báo `DEFERRABLE INITIALLY DEFERRED`: PostgreSQL hoãn kiểm tra đến cuối giao dịch,
cho phép tạo cặp hợp lệ trong cùng giao dịch và hoàn tác cả cặp nếu một phía sai.
`UNIQUE (ma_nv_phu_trach)` không cho một nhân viên phụ trách đồng thời hai chi nhánh.

```sql
-- PK là mã chi nhánh; thông tin liên hệ và ngày khai trương luôn bắt buộc.
CREATE TABLE chi_nhanh (
  -- Khóa chính nhận diện chi nhánh trong nhân sự, đơn và nhập hàng.
  ma_cn varchar(20) PRIMARY KEY,
  -- Tên/liên hệ, ngày mở cửa và trạng thái bắt buộc để vận hành.
  ten_cn varchar(120) NOT NULL,
  dia_chi_cn text NOT NULL,
  sdt_cn varchar(20) NOT NULL,
  ngay_khai_truong date NOT NULL,
  trang_thai_cn varchar(20) NOT NULL,
  -- UNIQUE không cho một nhân viên phụ trách hai chi nhánh.
  ma_nv_phu_trach varchar(20) NOT NULL UNIQUE,
  -- CHECK chỉ giới hạn miền trạng thái; người phụ trách hợp lệ cần function HR.
  CONSTRAINT ck_chi_nhanh_status
    CHECK (trang_thai_cn IN ('HOAT_DONG','NGUNG_HOAT_DONG'))
);

-- FK tự tham chiếu cho phép không có cấp trên ở nút gốc.
CREATE TABLE nhan_vien (
  -- Khóa chính của hồ sơ; email ở 001 tạm UNIQUE, 003 sẽ bỏ UNIQUE.
  ma_nv varchar(20) PRIMARY KEY,
  ho_ten varchar(120) NOT NULL,
  sdt_nv varchar(20) NOT NULL,
  email_nv varchar(254) NOT NULL UNIQUE,
  ngay_vao_lam date NOT NULL,
  trang_thai_nv varchar(20) NOT NULL,
  chuc_vu varchar(80) NOT NULL,
  -- numeric giữ chính xác tiền lương; CHECK từ chối giá trị âm.
  luong_ca_nhan numeric(14,2) NOT NULL CHECK (luong_ca_nhan >= 0),
  -- Cấp trên có thể NULL ở gốc cây quản lý.
  ma_cn varchar(20) NOT NULL,
  ma_nv_cap_tren varchar(20),
  CONSTRAINT ck_nhan_vien_status
    CHECK (trang_thai_nv IN ('DANG_LAM','NGUNG_LAM')),
  CONSTRAINT ck_khong_tu_quan_ly
    CHECK (ma_nv_cap_tren IS NULL OR ma_nv_cap_tren <> ma_nv),
  -- Hai FK được kiểm cuối giao dịch để tạo nhân viên và chi nhánh có tham chiếu vòng.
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
schema cuối**: migration 003 bỏ ràng buộc `nhan_vien_email_nv_key` vì email không
phải khóa ứng viên theo đặc tả.

## 2. Danh mục nhà cung cấp, nguyên liệu và sản phẩm

Các mã là PK; trạng thái được CHECK bằng tập giá trị, còn `numeric(14,2)` bảo
toàn giá tiền thập phân. `don_vi_tinh` của từng nguyên liệu phải đi cùng số lượng
khi tổng hợp tồn kho; không cộng trực tiếp g và ml thành một đại lượng vật lý.

```sql
CREATE TABLE nha_cung_cap (
  -- Khóa chính được phiếu nhập tham chiếu.
  ma_ncc varchar(20) PRIMARY KEY,
  ten_ncc varchar(160) NOT NULL,
  sdt_ncc varchar(20) NOT NULL,
  -- Email có thể chưa được cung cấp; các trường liên hệ còn lại bắt buộc.
  email_ncc varchar(254),
  dia_chi_ncc text NOT NULL,
  trang_thai_ncc varchar(20) NOT NULL,
  CONSTRAINT ck_ncc_status
    CHECK (trang_thai_ncc IN ('HOP_TAC','NGUNG_HOP_TAC'))
);

CREATE TABLE nguyen_lieu (
  -- Đơn vị g/ml đi cùng số lượng; không cộng hai đơn vị thành một tổng chung.
  ma_nl varchar(20) PRIMARY KEY,
  ten_nl varchar(160) NOT NULL,
  don_vi_tinh varchar(30) NOT NULL,
  cach_bao_quan text,
  trang_thai_nl varchar(20) NOT NULL,
  CONSTRAINT ck_nl_status
    CHECK (trang_thai_nl IN ('DANG_DUNG','NGUNG_DUNG'))
);

CREATE TABLE san_pham (
  -- Loại sản phẩm quyết định quan hệ món chính/topping ở function Sales.
  ma_sp varchar(20) PRIMARY KEY,
  ten_mon varchar(160) NOT NULL,
  kich_co varchar(30) NOT NULL,
  loai_sp varchar(20) NOT NULL,
  mo_ta_sp text,
  trang_thai_sp varchar(20) NOT NULL,
  -- Giá tiền dùng numeric thay cho số thực để tránh sai số nhị phân.
  gia_ban numeric(14,2) NOT NULL CHECK (gia_ban >= 0),
  CONSTRAINT ck_loai_sp CHECK (loai_sp IN ('DO_UONG','DO_AN_VAT','TOPPING')),
  CONSTRAINT ck_sp_status CHECK (trang_thai_sp IN ('DANG_BAN','NGUNG_BAN'))
);
```

DDL xác định kiểu sản phẩm và miền giá; function Inventory/trigger kiểm tra thêm
công thức và bảo toàn công thức khi sản phẩm đã xuất hiện trong dòng bán.

## 3. Phiếu nhập, đơn hàng và phân công

Kiểu `timestamptz` của PostgreSQL biểu diễn một thời điểm tuyệt đối. PostgreSQL
không lưu tên múi giờ hoặc độ lệch múi giờ ban đầu của dữ liệu nhập. Khi hiển
thị, giá trị được chuyển đổi theo cấu hình `TimeZone` của phiên làm việc. Trong
hệ thống này, ngày nghiệp vụ được xác định bằng múi giờ `Asia/Ho_Chi_Minh`.

`phieu_nhap` là phần thông tin chung của một lần nhận hàng, dùng `timestamptz` để lưu
thời điểm nhập. `don_hang` tách trạng thái xử lý khỏi trạng thái thanh toán, giữ thông tin
khách hàng tùy kênh và giá trị giảm giá. `phan_cong` dùng khóa ghép `(ma_nv, so_pc)`:
số phân công chỉ duy nhất trong phạm vi một nhân viên.

```sql
CREATE TABLE phieu_nhap (
  -- Thông tin chung của phiếu; dòng nguyên liệu ở chi_tiet_nhap.
  so_phieu varchar(20) PRIMARY KEY,
  -- Thời điểm nhập hàng; quyền nhập được kiểm tra theo thời điểm này.
  thoi_diem_nhap timestamptz NOT NULL,
  ghi_chu_nhap text,
  ma_ncc varchar(20) NOT NULL REFERENCES nha_cung_cap(ma_ncc),
  -- FK bảo toàn tham chiếu; trạng thái NCC và quyền/ca cần function kiểm thêm.
  ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn),
  ma_nv_nhan varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv)
);

CREATE TABLE don_hang (
  -- Mã đơn là PK; số phục vụ có phạm vi chi nhánh/ngày nghiệp vụ ở index riêng.
  ma_don varchar(20) PRIMARY KEY,
  -- Thời điểm tạo đơn; CHECK chỉ yêu cầu số phục vụ dương.
  thoi_diem_tao timestamptz NOT NULL,
  so_phuc_vu integer NOT NULL CHECK (so_phuc_vu > 0),
  kenh_ban varchar(20) NOT NULL,
  -- Trạng thái xử lý độc lập với trạng thái thanh toán.
  trang_thai_don varchar(20) NOT NULL,
  -- Thông tin khách có thể NULL cho tại chỗ/mang đi; giao hàng cần function kiểm đủ.
  ten_khach varchar(120),
  sdt_khach varchar(20),
  dia_chi_nhan text,
  -- Mặc định không giảm; function giới hạn phần trăm và tính tiền giảm thực tế.
  loai_giam varchar(20) NOT NULL DEFAULT 'KHONG_GIAM',
  gia_tri_giam numeric(14,2) NOT NULL DEFAULT 0 CHECK (gia_tri_giam >= 0),
  phuong_thuc_tt varchar(30),
  thoi_diem_tt timestamptz,
  -- Phương thức/thời điểm có thể NULL trước khi thanh toán.
  trang_thai_tt varchar(20) NOT NULL DEFAULT 'CHUA_THANH_TOAN',
  ma_tham_chieu varchar(100),
  ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn),
  ma_nv_lap varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv),
  -- Các CHECK bảo vệ miền giá trị; quy tắc chuyển trạng thái và thanh toán một lần ở Sales.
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
  -- so_pc chỉ duy nhất trong phạm vi nhân viên nhờ khóa chính ghép.
  ma_nv varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv),
  so_pc integer NOT NULL CHECK (so_pc > 0),
  ngay_lam date NOT NULL,
  gio_bat_dau time NOT NULL,
  gio_ket_thuc time NOT NULL,
  nhiem_vu varchar(160) NOT NULL,
  ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn),
  -- Hai UNIQUE chặn trùng mốc; function HR mới chặn mọi khoảng chồng nhau.
  PRIMARY KEY (ma_nv, so_pc),
  UNIQUE (ma_nv, ngay_lam, gio_bat_dau),
  UNIQUE (ma_nv, ngay_lam, gio_ket_thuc),
  -- CHECK chỉ đảm bảo thứ tự giờ trong một ca, chưa xét ca khác.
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
  -- Một đơn có nhiều dòng; số dòng chỉ duy nhất bên trong mã đơn.
  ma_don varchar(20) NOT NULL,
  so_dong integer NOT NULL CHECK (so_dong > 0),
  ma_sp varchar(20) NOT NULL REFERENCES san_pham(ma_sp),
  so_luong integer NOT NULL CHECK (so_luong > 0),
  -- Giá tại giao dịch dùng numeric; không bị ảnh hưởng khi danh mục đổi giá.
  don_gia_chot numeric(14,2) NOT NULL CHECK (don_gia_chot >= 0),
  ghi_chu_mon text,
  so_dong_cha integer,
  PRIMARY KEY (ma_don, so_dong),
  FOREIGN KEY (ma_don) REFERENCES don_hang(ma_don),
  -- FK ghép không cho dòng cha thuộc đơn khác; loại món cha do function kiểm.
  FOREIGN KEY (ma_don, so_dong_cha) REFERENCES dong_don(ma_don, so_dong)
);

CREATE TABLE nhan_vien_quyen (
  -- Khóa ghép không cho cấp trùng cùng mã quyền cho một nhân viên.
  ma_nv varchar(20) NOT NULL REFERENCES nhan_vien(ma_nv),
  quyen_thao_tac varchar(40) NOT NULL,
  PRIMARY KEY (ma_nv, quyen_thao_tac)
);

CREATE TABLE chi_tiet_nhap (
  -- Khóa ghép cho phép mỗi nguyên liệu xuất hiện một lần trên một phiếu.
  so_phieu varchar(20) NOT NULL REFERENCES phieu_nhap(so_phieu),
  ma_nl varchar(20) NOT NULL REFERENCES nguyen_lieu(ma_nl),
  so_luong_nhap numeric(14,3) NOT NULL CHECK (so_luong_nhap > 0),
  -- Đơn giá giữ chính xác hai chữ số thập phân; số lượng giữ ba chữ số.
  don_gia_nhap numeric(14,2) NOT NULL CHECK (don_gia_nhap >= 0),
  PRIMARY KEY (so_phieu, ma_nl)
);

CREATE TABLE cong_thuc (
  -- Khóa ghép: một nguyên liệu chỉ có một định lượng trong một sản phẩm.
  ma_sp varchar(20) NOT NULL REFERENCES san_pham(ma_sp),
  ma_nl varchar(20) NOT NULL REFERENCES nguyen_lieu(ma_nl),
  dinh_luong numeric(14,3) NOT NULL CHECK (dinh_luong > 0),
  -- CHECK bảo vệ lượng dương; việc khóa công thức sau lần bán đầu ở function.
  PRIMARY KEY (ma_sp, ma_nl)
);

-- Bảng này chỉ lưu ngưỡng cấu hình, không lưu số lượng tồn suy diễn.
CREATE TABLE ton (
  -- Cặp chi nhánh/nguyên liệu chỉ lưu ngưỡng cảnh báo, không lưu lượng tồn.
  ma_cn varchar(20) NOT NULL REFERENCES chi_nhanh(ma_cn),
  ma_nl varchar(20) NOT NULL REFERENCES nguyen_lieu(ma_nl),
  nguong_toi_thieu numeric(14,3) NOT NULL CHECK (nguong_toi_thieu >= 0),
  -- Khi chưa có hàng, view Inventory dùng ngưỡng mặc định 0.
  PRIMARY KEY (ma_cn, ma_nl)
);
```

Lượng tồn được tính từ chi tiết nhập trừ tiêu hao của đơn hoàn tất theo công
thức, bao gồm topping; lưu thêm số lượng tồn trong `ton` sẽ tạo hai nguồn số liệu
cần đồng bộ. Khi chưa có hàng `ton`, hệ thống dùng ngưỡng mặc định 0.

## 5. Thay đổi sau migration 001 và schema cuối

- Migration 002 chỉ ghi `COMMENT ON TABLE chi_nhanh` để liên kết tên logic;
  các ràng buộc nền nằm trong DDL của migration 001.
- Migration 003 bỏ `UNIQUE (email_nv)` và tạo lại index số phục vụ theo
  `Asia/Ho_Chi_Minh`. Do đó **không dùng** email UNIQUE hoặc múi giờ Bangkok
  trong mô tả schema cuối.
- Migration 004 cài view/function/sequence/trigger của ba module. Trình chạy
  migration quản lý giao dịch; migration khóa `dong_don, cong_thuc` trước khi
  kiểm tra điều kiện để ngăn dữ liệu bán/công thức thay đổi giữa bước kiểm tra
  và cài object. Nếu trùng tên hoặc dữ liệu lịch sử không hợp lệ, ngoại lệ sẽ
  hoàn tác toàn bộ migration.
- Migration 005 khóa tám bảng ở chế độ `ACCESS EXCLUSIVE`, kiểm tra trước số mã
  rỗng hoặc chỉ có khoảng trắng, rồi thêm tám ràng buộc CHECK. Khóa kéo dài đến
  hết giao dịch để dữ liệu không đổi giữa bước kiểm tra và `ADD CONSTRAINT`. Nếu
  có mã lỗi, giao dịch bị hoàn tác, không tự sửa dữ liệu. CHECK áp dụng cho `chi_nhanh.ma_cn`,
  `nhan_vien.ma_nv`, `nha_cung_cap.ma_ncc`, `nguyen_lieu.ma_nl`, `san_pham.ma_sp`,
  `phieu_nhap.so_phieu`, `don_hang.ma_don`, `nhan_vien_quyen.quyen_thao_tac`.
  Biểu thức chấp nhận ít nhất một ký tự không thuộc tập khoảng trắng, gồm cả các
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

-- 005: tám CHECK được cài sau bước kiểm tra trước và khóa bảng; biểu thức giống mã nguồn.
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
