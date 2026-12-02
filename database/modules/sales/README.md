# Sales – issue #3

Các operation runtime trong `queries/` và `procedures/` gọi SQL object đã review trong `sales_objects.sql`. Logic này được cài chính thức bởi migration `004_install_business_objects.sql`; test module vẫn cài file nguồn trong schema cô lập và test parity bảo đảm migration không lệch logic. Registry vẫn chờ M3 nghiệm thu trước khi bật operation.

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

Không sửa migration foundation 001–003. Test Sales ghi, query, concurrency và API vẫn chạy trong schema ngẫu nhiên riêng; test migration 004 bổ sung cài đặt ba module không stub, sequence, collision và rollback. Các test API chỉ bật Registry trong bộ nhớ; runtime vẫn PENDING.

## Trạng thái review và triển khai

- D2-01 (phương thức thanh toán), D2-02 (hủy đơn), D2-03 (phạm vi MVP) đã được leader phê duyệt và được ghi nhận trong `docs/SQL_CONTRACTS.md`.
- R-05/R-06/R-07 chỉ được coi là đóng sau khi leader review lại source và CI; commit/test pass không tự động đóng finding.
- Migration 004 đã chứa DDL được duyệt và rehearsal trên PostgreSQL thử nghiệm; điều này không xác nhận database production đã nâng cấp. Không bật Registry/đánh dấu IMPLEMENTED trước M3.
- Đã kiểm thử cả 10 operation qua API/Executor thật trong schema cô lập; còn gate tích hợp với function HR thật và Inventory thật sau khi các module được hợp nhất. Không thay thế gate này bằng permission stub của test Sales.
