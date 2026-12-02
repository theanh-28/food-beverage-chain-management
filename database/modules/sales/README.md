# Sales – issue #3

Các operation runtime trong `queries/` và `procedures/` gọi SQL object do module Sales đề xuất trong `sales_objects.sql`. File object là DDL proposal, không phải migration tự chạy trong runtime. CI cài DDL này trong test transaction/schema cô lập để kiểm thử; môi trường ứng dụng chưa được cài DDL production. Theo quy ước repository, leader cần cấp số migration tuần tự và review dependency trước khi triển khai.

## Phạm vi trong nhánh

- `sales.list_orders`, `sales.order_detail`: truy vấn danh sách và chi tiết đơn; chi tiết dùng `fn_calculate_order_totals`.
- `sales.create_draft`: tạo đơn nháp, sinh mã đơn và số phục vụ theo chi nhánh/ngày Việt Nam; timestamp và kiểm quyền được xác định sau advisory lock. Nếu phải chờ qua nửa đêm, function lấy lock cho ngày Việt Nam mới trước khi cấp số.
- `sales.add_line`: khóa đơn, kiểm tra sản phẩm đang bán, quy tắc đồ uống/topping và chốt giá hiện tại.
- `sales.update_line`, `sales.delete_line`: chỉ sửa đơn nháp chưa thanh toán; xóa dòng cha khi còn topping bị từ chối.
- `sales.update_order`: cập nhật kênh, giảm giá, thông tin khách; kênh chỉ đổi khi NHAP.
- `sales.confirm_order`: khóa đơn, sau đó lấy timestamp nghiệp vụ, kiểm quyền SELL, yêu cầu món chính, chốt giá.
- `sales.pay_order`: khóa dòng đơn hàng trong transaction READ COMMITTED để chống thanh toán trùng; timestamp thanh toán lấy sau khi có khóa; chỉ nhận `TIEN_MAT`/`CHUYEN_KHOAN`, kiểm tra reference theo D2-01 đã được leader duyệt.
- `sales.change_status`: khóa đơn rồi lấy timestamp/kiểm quyền SELL; áp dụng state machine; chỉ hủy `NHAP`/`DA_XAC_NHAN` chưa thanh toán theo D2-02 đã được leader duyệt.

## Phụ thuộc liên module

- HR: `fn_check_employee_permission(employee_id, permission, branch_id, occurred_at)`; Sales truyền mã quyền `SELL`.
- Inventory: danh mục sản phẩm trong `san_pham`; Sales không tự kiểm tra tồn kho và không giữ kho (B13).
- Analytics: `fn_calculate_order_totals` là nguồn tính tổng tiền chính thức.

## Cài đặt và kiểm thử

Leader cần tích hợp DDL từ `sales_objects.sql` vào migration mới sau khi review. Không sửa các migration foundation 001–003. GitHub Actions hiện chạy migration foundation, Ruff và pytest. Toàn bộ test SQL ghi (happy path, validation, payment, cancellation), test `list_orders` và test concurrency/API đều chạy trong schema ngẫu nhiên riêng; foundation migrations 001–003 được cài trong schema đó, `search_path` không có fallback `public`, cleanup chỉ dùng `DROP SCHEMA ... CASCADE`. Test Sales cài DDL với HR permission stub, sau đó kiểm tra happy path và các trường hợp biên: delivery thiếu thông tin, quyền bị từ chối, topping sai cha/lồng cấp, xóa dòng cha khi còn topping, số lượng không hợp lệ, giảm giá phần trăm/số tiền, chốt giá tại xác nhận, sửa/xóa sau thanh toán và chuyển trạng thái sai. Một API integration test khác tạm bật trạng thái IMPLEMENTED trong bộ nhớ cho đúng 10 Sales operations, gọi lần lượt qua FastAPI TestClient và SqlExecutor thật trong schema cô lập; test không sửa Registry source và kiểm tra cả HTTP 400/rollback cho xác nhận đơn rỗng. HR permission trong test vẫn là stub, chưa thay thế tích hợp với function HR thật. Test concurrency dùng các kết nối PostgreSQL độc lập, theo dõi PID chặn bằng `pg_blocking_pids` và statement timeout; kiểm tra cấp số phục vụ đồng thời, thanh toán trùng và hai thứ tự khóa sản phẩm Sales/Inventory. Test transition giữ row lock ở một connection, để connection khác gọi confirm/pay/change_status rồi kiểm timestamp và HR audit sau khi nhả khóa.  Test dùng statement_timeout và theo dõi PID chặn bằng pg_blocking_pids để kiểm tra cấp số phục vụ đồng thời cùng chi nhánh/ngày, thanh toán trùng và hai thứ tự khóa sản phẩm giữa Sales/Inventory. Bộ test còn bao phủ tab/newline-only trong customer delivery, rollback khi cập nhật dữ liệu giao hàng không hợp lệ, phương thức thanh toán hợp lệ/không hợp lệ, chính sách hủy, tổng tiền suy diễn vượt `numeric(14,2)` nhưng vẫn đọc được, từ chối discount vượt miền cột, và chặn integer ngoài int4 bằng HTTP 422. Tổng tiền suy diễn dùng `numeric` không giới hạn; cột lưu discount vẫn `numeric(14,2)`. D2-03 giới hạn MVP một lần thanh toán/một phương thức; split payment và refund được deferred. CI mới nhất đang chạy trên commit cập nhật này. Vẫn cần kiểm thử tích hợp với Function HR thật sau khi migration HR được hợp nhất.

## Trạng thái review và triển khai

- D2-01 (phương thức thanh toán), D2-02 (hủy đơn), D2-03 (phạm vi MVP) đã được leader phê duyệt và được ghi nhận trong `docs/SQL_CONTRACTS.md`.
- R-05/R-06/R-07 chỉ được coi là đóng sau khi leader review lại source và CI; commit/test pass không tự động đóng finding.
- DDL vẫn là proposal, chưa được cấp số migration hoặc triển khai production. Không bật Registry/đánh dấu IMPLEMENTED và không merge trước khi leader nghiệm thu.
- Đã kiểm thử cả 10 operation qua API/Executor thật trong schema cô lập; còn gate tích hợp với function HR thật và Inventory thật sau khi các module được hợp nhất. Không thay thế gate này bằng permission stub của test Sales.
