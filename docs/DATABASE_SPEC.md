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
