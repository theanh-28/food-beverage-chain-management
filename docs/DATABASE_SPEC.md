# Đặc tả database foundation

Ba migration `001`-`003` là lịch sử có SHA-256; không sửa byte, comment hay line ending. `.gitattributes` giữ LF cho migration. Tên vật lý là lowercase snake_case, ví dụ `CHI_NHANH → chi_nhanh`, `MaCN → ma_cn`; đối chiếu đầy đủ tại mục 3.3 của PDF.

## 13 bảng và khóa

| Báo cáo | Bảng | PK | Điểm cần lưu ý |
|---|---|---|---|
| CHI_NHANH | `chi_nhanh` | `ma_cn` | `ma_nv_phu_trach` UNIQUE, FK deferred tới nhân viên. |
| NHAN_VIEN | `nhan_vien` | `ma_nv` | FK branch và tự tham chiếu manager. |
| NHAN_VIEN_QUYEN | `nhan_vien_quyen` | `(ma_nv, quyen_thao_tac)` | Quyền vẫn là dữ liệu nghiệp vụ. |
| PHAN_CONG | `phan_cong` | `(ma_nv, so_pc)` | Ca theo nhân viên. |
| NHA_CUNG_CAP | `nha_cung_cap` | `ma_ncc` | Danh mục NCC. |
| PHIEU_NHAP | `phieu_nhap` | `so_phieu` | FK NCC, branch, nhân viên nhận. |
| CHI_TIET_NHAP | `chi_tiet_nhap` | `(so_phieu, ma_nl)` | Một nguyên liệu một lần/phiếu. |
| NGUYEN_LIEU | `nguyen_lieu` | `ma_nl` | Đơn vị cơ sở. |
| SAN_PHAM | `san_pham` | `ma_sp` | Giá hiện hành toàn chuỗi. |
| CONG_THUC | `cong_thuc` | `(ma_sp, ma_nl)` | Định lượng dương. |
| TON | `ton` | `(ma_cn, ma_nl)` | Chỉ lưu ngưỡng; lượng tồn suy diễn. |
| DON_HANG | `don_hang` | `ma_don` | số phục vụ unique theo branch/ngày `Asia/Ho_Chi_Minh`. |
| DONG_DON | `dong_don` | `(ma_don, so_dong)` | FK ghép dòng cha topping cùng đơn. |

## Quy ước vật lý

Tiền dùng `numeric(14,2)`; định lượng/ngưỡng dùng `numeric(14,3)`; ngày `date`; thời gian ca `time`; thời điểm giao dịch `timestamptz`. Không dùng `float` cho tiền. Không lưu tiền hàng, tiền giảm thực tế, tiền phải trả, thành tiền nhập hoặc lượng tồn vì là giá trị suy diễn.

`chi_nhanh` và `nhan_vien` tham chiếu vòng, nên khởi tạo branch và employee phụ trách trong cùng transaction; Foreign Key được kiểm tra khi commit. Các ràng buộc như cycle quản lý, ca chồng, cha topping đúng loại, bảo toàn sau thanh toán và công thức đã dùng thuộc SQL module, không phải foundation.

## Đối chiếu B01, R12 và R14

PK/UNIQUE bảo đảm mã duy nhất. Migration `005_nonempty_identifiers.sql` bổ sung 8 CHECK cho mã gốc và mã quyền, cấm mã rỗng/toàn whitespace; migration 001–004 giữ nguyên. Các cột FK phụ thuộc mã gốc nên không cần lặp CHECK trên từng FK. Danh mục sản phẩm có thể được tạo trước công thức; trigger `trg_inventory_require_recipe` trên `dong_don` chặn sử dụng sản phẩm chưa có công thức.

Thành tiền từng dòng nhập bằng `so_luong_nhap * don_gia_nhap`; tổng giá trị phiếu là tổng các thành tiền. Ví dụ đọc phiếu `PN1` (thay mã khi chạy thực tế), dùng `numeric` suy diễn không ép lại `numeric(14,2)`:

```sql
SELECT d.so_phieu, d.ma_nl, d.so_luong_nhap, d.don_gia_nhap,
       d.so_luong_nhap * d.don_gia_nhap AS thanh_tien,
       sum(d.so_luong_nhap * d.don_gia_nhap)
           OVER (PARTITION BY d.so_phieu) AS tong_gia_tri_phieu
FROM chi_tiet_nhap AS d
WHERE d.so_phieu = 'PN1'
ORDER BY d.ma_nl;
```

Tích `numeric(14,3) × numeric(14,2)` có thể có 5 chữ số thập phân; truy vấn giữ nguyên kết quả chính xác. Không lưu hai giá trị suy diễn vào bảng.

`inventory.receipt_detail` tính `line_amount` cho từng nguyên liệu và `total_amount`
cho header bằng `numeric` tại thời điểm đọc. JSON lồng nhau đưa số thập phân ra
chuỗi để API không làm mất độ chính xác; không thêm cột suy diễn vào schema.

## Bổ sung Phase 2 (Migration 007)

Migration `007_integrity_and_date_validation.sql` bổ sung:

1. **2 CHECK giảm giá trên `don_hang` (F01):**
   - `ck_don_hang_percentage_range`: `CHECK (loai_giam <> 'PHAN_TRAM' OR gia_tri_giam <= 100)`
   - `ck_don_hang_no_discount_zero`: `CHECK (loai_giam <> 'KHONG_GIAM' OR gia_tri_giam = 0)`
2. **15 CHECK văn bản bắt buộc không rỗng / không toàn khoảng trắng (F02):**
   Áp dụng biểu thức `CHECK (column_name ~ U&'[^[:space:]\0085\00A0\2007\202F]')` cho:
   - `chi_nhanh`: `ten_cn`, `dia_chi_cn`, `sdt_cn`
   - `nhan_vien`: `ho_ten`, `sdt_nv`, `email_nv`, `chuc_vu`
   - `nha_cung_cap`: `ten_ncc`, `sdt_ncc`, `dia_chi_ncc`
   - `nguyen_lieu`: `ten_nl`, `don_vi_tinh`
   - `san_pham`: `ten_mon`, `kich_co`
   - `phan_cong`: `nhiem_vu`
3. **7 function cập nhật definition runtime (F03, F04):**
   - `fn_hr_save_employee`: giữ bản sửa `006`, từ chối đổi `ngay_vao_lam` nếu làm vô hiệu `phan_cong`, `don_hang` hoặc `phieu_nhap` (ngày theo `Asia/Ho_Chi_Minh`).
   - `fn_hr_save_branch`: từ chối đổi `ngay_khai_truong` nếu làm vô hiệu `phan_cong`, `don_hang` hoặc `phieu_nhap` tại chi nhánh.
   - `fn_hr_save_assignment`: khóa `nhan_vien, chi_nhanh` cùng thứ tự HR, kiểm tra `work_date >= ngay_vao_lam` và `work_date >= ngay_khai_truong` trên bản ghi hiệu lực.
   - `fn_check_employee_permission`: bổ sung `EMPLOYEE_NOT_STARTED` và `BRANCH_NOT_OPENED` trước `PERMISSION_DENIED`.
   - `fn_hr_revenue`, `fn_hr_top_products`, `fn_calculate_inventory`: từ chối `date_from > date_to` bằng `RAISE EXCEPTION` trước khi truy vấn.

## Bổ sung hardening nộp bài (Migration 008, đang review)

`008_sales_confirmation_integrity.sql` chỉ thay definition của
`fn_sales_confirm_order`. Khi xác nhận đơn nháp, function khóa sản phẩm theo mã,
kiểm mọi món chính và topping còn `DANG_BAN`, rồi chốt giá khi khóa vẫn được giữ.
Không thay đổi 13 bảng hoặc các CHECK đã cài qua migration 001–007.
