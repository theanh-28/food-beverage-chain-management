-- sales.change_status: kiểm quyền và chuyển trạng thái theo luồng hợp lệ.
-- Input: order_id, status, employee_id. Output: trạng thái đơn và thanh toán.
-- R9/B10-B11; SQL từ chối hủy đơn đã trả hoặc bỏ qua bước chế biến.
SELECT * FROM fn_sales_change_status(
    %(order_id)s::text, %(status)s::text, %(employee_id)s::text
);
