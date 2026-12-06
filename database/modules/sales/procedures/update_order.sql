-- Cập nhật kênh bán, thông tin khách hàng hoặc giảm giá (R6, R8).
-- Đơn giao hàng phải có đủ thông tin khách; giảm giá phải hợp lệ (B08, B09).
-- Không thay đổi dữ liệu trái quy định sau khi thanh toán (B11).
-- Tham số truyền vào là NULL sẽ giữ giá trị cũ.
SELECT * FROM fn_sales_update_order(
    %(order_id)s::text, %(sales_channel)s::text, %(discount_type)s::text,
    %(discount_value)s::numeric, %(customer)s::jsonb
);
