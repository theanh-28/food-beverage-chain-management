-- Chuyển đơn sang chế biến, hoàn tất hoặc hủy theo quy tắc nghiệp vụ (R10).
-- Nhân viên thao tác phải có quyền bán hàng và ca làm việc hợp lệ (B02).
-- Chỉ chế biến và hoàn tất đơn đã thanh toán; không hủy đơn đã thanh toán khi chưa có chức năng hoàn tiền (B10, B11).
SELECT * FROM fn_sales_change_status(
    %(order_id)s::text, %(status)s::text, %(employee_id)s::text
);
