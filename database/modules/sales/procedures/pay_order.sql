-- Thanh toán đơn hàng đã được xác nhận và chưa thanh toán (R9, B10).
-- Khóa dòng đơn hàng để ngăn thanh toán trùng (B11).
-- Thanh toán chuyển khoản bắt buộc có mã tham chiếu.
SELECT * FROM fn_sales_pay_order(
    %(order_id)s::text, %(payment_method)s::text, %(reference)s::text
);
