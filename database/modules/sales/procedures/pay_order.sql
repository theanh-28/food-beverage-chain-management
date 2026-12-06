-- sales.pay_order: khóa hàng đơn để ngăn thanh toán trùng trong READ COMMITTED.
-- Input: order_id, payment_method, reference?. Output: trạng thái, paid_at, amount_due.
-- R9/R10/B10/B11; chỉ DA_XAC_NHAN chưa trả, chuyển khoản cần mã tham chiếu.
SELECT * FROM fn_sales_pay_order(
    %(order_id)s::text, %(payment_method)s::text, %(reference)s::text
);
