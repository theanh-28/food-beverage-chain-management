-- sales.create_draft: SQL sinh mã đơn/số phục vụ và lưu đơn NHAP.
SELECT * FROM fn_sales_create_draft(
    %(branch_id)s::text, %(employee_id)s::text, %(sales_channel)s::text, %(customer)s::jsonb
);