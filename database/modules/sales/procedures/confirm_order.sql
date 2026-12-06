-- sales.confirm_order: kiểm quyền, món chính và chốt giá tại thời điểm xác nhận.
SELECT * FROM fn_sales_confirm_order(%(order_id)s::text, %(employee_id)s::text);