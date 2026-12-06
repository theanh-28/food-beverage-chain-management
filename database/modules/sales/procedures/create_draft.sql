-- Chức năng sales.create_draft: tạo đơn NHAP cho ba kênh bán (yêu cầu R6).
-- Quy tắc B02: nhân viên có quyền SELL và ca tại đúng chi nhánh/thời điểm.
-- Quy tắc B09: GIAO_HANG cần tên, điện thoại và địa chỉ khách có nội dung.
-- Đầu vào branch_id, employee_id, sales_channel và customer JSONB;
-- customer có thể NULL ở hai kênh còn lại. Kết quả gồm order_id, service_no,
-- order_status và created_at. fn_sales_create_draft dùng khóa tư vấn
-- (advisory lock) theo chi nhánh/ngày Việt Nam trước khi cấp số phục vụ.
SELECT * FROM fn_sales_create_draft(
    %(branch_id)s::text, %(employee_id)s::text, %(sales_channel)s::text, %(customer)s::jsonb
);
