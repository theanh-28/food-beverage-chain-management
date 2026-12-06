-- Tạo đơn hàng ở trạng thái nháp theo kênh bán được chọn (R6).
-- Nhân viên phải có quyền bán hàng và ca làm việc hợp lệ (B02).
-- Đơn giao hàng cần đủ tên, số điện thoại và địa chỉ khách hàng (B09).
-- Khóa tư vấn ngăn cấp trùng số phục vụ theo chi nhánh và ngày.
SELECT * FROM fn_sales_create_draft(
    %(branch_id)s::text, %(employee_id)s::text, %(sales_channel)s::text, %(customer)s::jsonb
);
