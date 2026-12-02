-- sales.pay_order: khóa hàng đơn để ngăn thanh toán trùng trong READ COMMITTED.
SELECT * FROM fn_sales_pay_order(
    %(order_id)s::text, %(payment_method)s::text, %(reference)s::text
);