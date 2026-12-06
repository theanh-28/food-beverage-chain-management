-- sales.create_draft: SQL sinh mã đơn/số phục vụ và lưu đơn NHAP.
-- Input: branch_id, employee_id, sales_channel, customer JSONB (NULL nếu không giao hàng).
-- Output: order_id, service_no, order_status, created_at. R6/B02/B09.
-- Function kiểm SELL/ca, khách giao hàng và cấp số an toàn bằng advisory lock.
SELECT * FROM fn_sales_create_draft(
    %(branch_id)s::text, %(employee_id)s::text, %(sales_channel)s::text, %(customer)s::jsonb
);
