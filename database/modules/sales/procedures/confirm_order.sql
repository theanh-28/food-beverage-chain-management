-- sales.confirm_order: kiểm quyền, món chính và chốt giá tại thời điểm xác nhận.
-- Input: order_id, employee_id. Output: trạng thái, thời điểm và tổng tiền.
-- R7/R9/R10, B02/B06-B11; chỉ xác nhận đơn NHAP chưa thanh toán có món chính.
SELECT * FROM fn_sales_confirm_order(%(order_id)s::text, %(employee_id)s::text);
