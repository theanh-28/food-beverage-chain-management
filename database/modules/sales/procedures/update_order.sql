-- sales.update_order: cập nhật kênh, giảm giá và thông tin khách hàng.
-- Input: order_id, sales_channel?, discount_type?, discount_value?, customer?.
-- Output: kênh, giảm thực tế và phải trả. R6/R8/R10, B08-B11; NULL giữ trường cũ.
SELECT * FROM fn_sales_update_order(
    %(order_id)s::text, %(sales_channel)s::text, %(discount_type)s::text,
    %(discount_value)s::numeric, %(customer)s::jsonb
);
