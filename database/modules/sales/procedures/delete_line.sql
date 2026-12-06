-- sales.delete_line: phải xóa topping trước dòng đồ uống cha.
-- Input: order_id + line_no. Output: deleted. R7/B06/B11.
-- Function khóa đơn và từ chối xóa ngoài NHAP chưa thanh toán.
SELECT * FROM fn_sales_delete_line(%(order_id)s::text, %(line_no)s::integer);
