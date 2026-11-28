# Phân công SQL - Sales

**Phụ trách:** Hoàng Hoài Nam. **Nhánh:** `feat/sql-sales`. Phạm vi là `DON_HANG`, `DONG_DON` và 10 operation `sales.*` trong Registry.

Đặt query trong `database/modules/sales/queries/`, View/Function/Procedure/Trigger/Test trong thư mục tương ứng. Triển khai danh sách/chi tiết đơn; tạo nháp; thêm/sửa/xóa dòng; topping; giảm giá; xác nhận; thanh toán; đổi trạng thái. Bao phủ R6-R10 và B02, B05-B11: số phục vụ, giá chốt, tổng/giảm suy diễn, thanh toán một lần và bảo toàn sau thanh toán.

HR cung cấp quyền bán hàng và phân công; Inventory cung cấp danh mục/công thức; Analytics đọc doanh thu đơn đã thanh toán. Dùng JOIN, View, Function/Procedure, Trigger, Transaction/locking khi phù hợp; không tự giữ kho/chặn bán. Kiểm thử topping sai cha, thiếu món chính, thanh toán trùng, trạng thái sai và sửa sau thanh toán. Mỗi operation cần contract, SQL, test và PR; không push trực tiếp `main`.
