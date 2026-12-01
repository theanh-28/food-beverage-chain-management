-- sales.update_order: cập nhật kênh, giảm giá và thông tin khách hàng.
SELECT * FROM fn_sales_update_order(
    %(order_id)s::text, %(sales_channel)s::text, %(discount_type)s::text,
    %(discount_value)s::numeric, %(customer)s::jsonb
);