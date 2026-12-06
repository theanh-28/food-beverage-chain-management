-- Chức năng sales.update_order: sửa kênh, khách hàng hoặc giảm giá (R6/R8).
-- Quy tắc B08: giảm phần trăm tính trên tiền hàng và làm tròn hai chữ số;
-- B09: chuyển sang GIAO_HANG phải có đủ thông tin khách; B11: không sửa
-- đơn đã thanh toán, hoàn tất hoặc hủy.
-- Đầu vào order_id cùng các trường sales_channel, discount_type,
-- discount_value, customer tùy chọn; NULL ở tham số cấp cao giữ giá trị cũ.
-- Kết quả gồm kênh, loại/giá trị giảm, giảm thực tế và số phải trả.
-- Function khóa đơn và gọi fn_calculate_order_totals sau khi cập nhật.
SELECT * FROM fn_sales_update_order(
    %(order_id)s::text, %(sales_channel)s::text, %(discount_type)s::text,
    %(discount_value)s::numeric, %(customer)s::jsonb
);
