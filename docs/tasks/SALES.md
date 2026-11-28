# Phân công SQL - Sales

**Phụ trách:** Hoàng Hoài Nam. **Nhánh:** `feat/sql-sales`. **Phạm vi:** `DON_HANG`, `DONG_DON`, 10 operation `sales.*`. Đặc tả input/output chính thức nằm tại [SQL_CONTRACTS.md](../SQL_CONTRACTS.md); không tự đổi Registry hoặc schema foundation.

## Mục tiêu và phụ thuộc

Triển khai luồng đơn nháp, dòng món/topping, giảm giá, xác nhận, thanh toán và trạng thái theo R6-R10, B02, B05-B11. HR phải cung cấp object kiểm tra quyền bán hàng/phân công; Inventory cung cấp danh mục sản phẩm/công thức; Analytics chỉ đọc kết quả đơn đã thanh toán. Không tự giữ kho hoặc chặn bán theo tồn (B13).

| Operation | Skeleton | Công việc và nghiệm thu |
|---|---|---|
| `sales.list_orders` | `database/modules/sales/queries/list_orders.sql` | Danh sách có filter NULL; trả đúng header contract. |
| `sales.order_detail` | `queries/order_detail.sql` | Header, thanh toán, dòng món/topping cùng đơn. |
| `sales.create_draft` | `procedures/create_draft.sql` | Sinh/lưu đơn nháp, số phục vụ, kiểm quyền/phân công. |
| `sales.add_line` | `procedures/add_line.sql` | Món chính/topping đúng cha, mỗi ly đồ uống số lượng 1. |
| `sales.update_line` | `procedures/update_line.sql` | Chỉ sửa trạng thái cho phép; giữ lịch sử sau thanh toán. |
| `sales.delete_line` | `procedures/delete_line.sql` | Quy tắc dòng cha-topping đã thống nhất với leader. |
| `sales.update_order` | `procedures/update_order.sql` | Khách/kênh bán/giảm giá theo B08-B09; chỉ đổi kênh khi `NHAP`, không sửa sau thanh toán. |
| `sales.confirm_order` | `procedures/confirm_order.sql` | Có món chính, chốt giá, trả tổng do SQL tính. |
| `sales.pay_order` | `procedures/pay_order.sql` | Một lần thanh toán, đúng trạng thái, xử lý cạnh tranh. |
| `sales.change_status` | `procedures/change_status.sql` | Chỉ các chuyển trạng thái B10; hoàn tất phải đã thanh toán. |

## Object, kỹ thuật và thứ tự đề xuất

1. Dùng `fn_check_employee_permission` và `fn_calculate_order_totals` theo SQL contract.
2. Viết query đọc, sau đó procedure dòng đơn và object tính tiền/giảm giá.
3. Viết transaction xác nhận/thanh toán dùng `READ COMMITTED`, row-level locking và test hai kết nối độc lập.
4. Bổ sung Trigger/Function/View chỉ khi cần bảo toàn B06-B11; DDL đưa vào migration mới đã review, không vào runtime SQL.

Vận dụng JOIN, GROUP BY, subquery/CTE, View, Function/Procedure, Trigger, Transaction và locking khi thật sự phục vụ yêu cầu. Không dùng kỹ thuật chỉ để đủ danh sách.

## Test bắt buộc và bàn giao

- Topping sai đơn/sai cha, topping nhiều cấp, ly đồ uống có số lượng khác 1.
- Xác nhận đơn không có món chính; giảm phần trăm/số tiền biên; giá chốt không đổi sau đổi giá.
- Thanh toán sai trạng thái, thanh toán trùng đồng thời (locking cùng transaction), hủy/chuyển trạng thái sai, sửa/xóa sau thanh toán.
- Quyền hoặc phân công không bao phủ thời điểm giao dịch.

Mỗi PR từ `feat/sql-sales` phải có SQL, migration DDL (nếu có), test module, cập nhật contract/Registry và mô tả dependency. Không push `main`, không đánh dấu `IMPLEMENTED` khi chỉ có skeleton.
