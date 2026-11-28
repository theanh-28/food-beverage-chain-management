# Phân công SQL - Inventory

**Phụ trách:** Lê Nguyễn Trung Kiên. **Nhánh:** `feat/sql-inventory`. Phạm vi: `SAN_PHAM`, `NGUYEN_LIEU`, `CONG_THUC`, `NHA_CUNG_CAP`, `PHIEU_NHAP`, `CHI_TIET_NHAP`, `TON` và 14 operation `inventory.*`.

Triển khai danh mục, công thức, phiếu nhập nhiều dòng, tồn kho, ngưỡng và cảnh báo; bao phủ R5, R11-R15, B02, B05, B07, B12-B13. Tồn, thành tiền và tiêu hao là suy diễn; không lưu dư thừa, không thêm giữ kho/chặn bán.

Đặt file dưới `database/modules/inventory/`. HR cung cấp quyền nhập/phân công; Sales cung cấp đơn hoàn tất để tiêu hao. Kiểm thử phiếu không dòng, nguyên liệu trùng, định lượng âm, công thức đã dùng và cảnh báo tồn. Mỗi operation cần contract, SQL, test và PR từ `feat/sql-inventory`.
