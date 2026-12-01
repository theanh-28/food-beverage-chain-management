# Sales – issue #3

Các operation runtime trong `queries/` và `procedures/` gọi SQL object do module Sales đề xuất trong `sales_objects.sql`. File object là DDL proposal, không phải migration tự chạy. Theo quy ước repository, leader cần cấp số migration tuần tự và review dependency trước khi cài đặt.

## Phạm vi trong nhánh

- `sales.list_orders`, `sales.order_detail`: truy vấn danh sách và chi tiết đơn; chi tiết dùng `fn_calculate_order_totals`.
- `sales.create_draft`: tạo đơn nháp, sinh mã đơn và số phục vụ theo chi nhánh/ngày Việt Nam.
- `sales.add_line`: khóa đơn, kiểm tra sản phẩm đang bán, quy tắc đồ uống/topping và chốt giá hiện tại.
- `sales.update_line`, `sales.delete_line`: chỉ sửa đơn nháp chưa thanh toán; xóa dòng cha khi còn topping bị từ chối.
- `sales.update_order`: cập nhật kênh, giảm giá, thông tin khách; kênh chỉ đổi khi NHAP.
- `sales.confirm_order`: kiểm quyền SELL, yêu cầu món chính, chốt giá.
- `sales.pay_order`: khóa dòng đơn hàng trong transaction READ COMMITTED để chống thanh toán trùng.
- `sales.change_status`: kiểm quyền và các chuyển trạng thái theo luồng.

## Phụ thuộc liên module

- HR: `fn_check_employee_permission(employee_id, permission, branch_id, occurred_at)`; Sales truyền mã quyền `SELL`.
- Inventory: danh mục sản phẩm trong `san_pham`; Sales không tự kiểm tra tồn kho và không giữ kho (B13).
- Analytics: `fn_calculate_order_totals` là nguồn tính tổng tiền chính thức.

## Cài đặt và kiểm thử

Leader cần tích hợp DDL từ `sales_objects.sql` vào migration mới sau khi review. Không sửa các migration foundation 001–003. GitHub Actions hiện chạy migration foundation, Ruff và pytest. Test Sales cài DDL trong transaction có HR permission stub, sau đó kiểm tra happy path và các trường hợp biên: delivery thiếu thông tin, quyền bị từ chối, topping sai cha/lồng cấp, xóa dòng cha khi còn topping, số lượng không hợp lệ, giảm giá phần trăm/số tiền, chốt giá tại xác nhận, sửa/xóa sau thanh toán và chuyển trạng thái sai. Test concurrency dùng các kết nối PostgreSQL độc lập để kiểm tra thanh toán trùng và hai thứ tự khóa sản phẩm giữa Sales/Inventory: Inventory đổi loại trước thì Sales phải chờ và đọc lại loại mới; Sales thêm dòng trước thì Inventory phải chờ rồi từ chối đổi loại vì sản phẩm đã phát sinh đơn. Fixture concurrency chạy trong schema ngẫu nhiên riêng, dùng statement_timeout, theo dõi PID chặn bằng pg_blocking_pids và luôn DROP SCHEMA trong finally. Bộ CI mới nhất chạy Ruff thành công và 29 test pass. Vẫn cần kiểm thử tích hợp với Function HR thật sau khi migration HR được hợp nhất.

## Các điểm còn chờ review

1. Miền giá trị `payment_method` và quy tắc `reference` chưa được đặc tả đầy đủ trong PDF/contract. Hiện SQL chỉ yêu cầu phương thức không rỗng và giới hạn độ dài reference theo cột; chưa hardcode các phương thức.
2. Quy tắc nghiệp vụ cho phép hủy đơn ở từng trạng thái cần leader đối chiếu với B10.
3. DDL chưa được cấp số migration, cài trên PostgreSQL hoặc kiểm thử tích hợp; không đánh dấu operation IMPLEMENTED trước review.
