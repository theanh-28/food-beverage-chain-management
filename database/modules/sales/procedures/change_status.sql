-- sales.change_status: kiểm quyền và chuyển trạng thái theo luồng hợp lệ.
SELECT * FROM fn_sales_change_status(
    %(order_id)s::text, %(status)s::text, %(employee_id)s::text
);