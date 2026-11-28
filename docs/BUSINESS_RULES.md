# Yêu cầu và quy tắc nghiệp vụ

Nguồn chuẩn là `nhom_11.pdf`. Foundation chỉ thực thi PK/FK/UNIQUE/NOT NULL/CHECK một dòng, FK vòng deferred, FK ghép topping, miền số/trạng thái và tính duy nhất số phục vụ. Các quy tắc liên dòng/liên bảng dưới đây vẫn **SQL_PENDING**.

| Nhóm | Yêu cầu | Trạng thái foundation / module |
|---|---|---|
| R1-R4 | Chi nhánh-người phụ trách, nhân viên, cấp trên, phân công | Cấu trúc/FK có sẵn; HR triển khai B02-B04. |
| R5 | Sản phẩm, kích cỡ, loại, giá | Cột/CHECK giá có sẵn; Inventory quản lý lịch sử. |
| R6-R10 | Đơn, topping, giảm giá, thanh toán, giá chốt | Cấu trúc/FK ghép có sẵn; Sales triển khai B06-B11. |
| R11-R14 | Nguyên liệu, công thức, NCC, phiếu nhập | Cấu trúc/PK ghép có sẵn; Inventory triển khai B02,B05,B07,B12-B13. |
| R15 | Tồn suy diễn, cảnh báo, doanh thu | Không lưu tổng/tồn; Inventory và HR & Analytics triển khai query/view. |

## B01-B13

- **B01:** mã định danh duy nhất; PK/UNIQUE foundation, phạm vi số bộ phận do SQL module giữ.
- **B02:** quyền, phân công, branch đúng thời điểm cho bán/nhập - HR cung cấp, Sales/Inventory gọi.
- **B03:** không tự quản lý/chu trình - HR.
- **B04:** giờ ca hợp lệ, không chồng - CHECK cơ bản đã có, HR kiểm tra overlap.
- **B05:** miền số - CHECK foundation; module kiểm tra object JSON và ngữ cảnh.
- **B06-B07:** món chính/topping, chốt giá/tính tiền/tiêu hao - Sales/Inventory.
- **B08-B11:** giảm giá, khách giao hàng, thanh toán/trạng thái/bảo toàn - Sales.
- **B12:** một nguyên liệu một lần trong phiếu - PK có sẵn, Inventory kiểm tra phiếu có dòng.
- **B13:** nhân viên tự kiểm khả năng phục vụ; tồn hỗ trợ theo dõi, công thức lịch sử - Inventory/Sales.
