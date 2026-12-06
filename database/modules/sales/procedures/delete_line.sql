-- Xóa dòng món trong đơn nháp chưa thanh toán (R7, B11).
-- Phải xóa các topping con trước khi xóa dòng đồ uống cha (B06).
SELECT * FROM fn_sales_delete_line(%(order_id)s::text, %(line_no)s::integer);
