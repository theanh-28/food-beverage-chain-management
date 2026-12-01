-- sales.delete_line: phải xóa topping trước dòng đồ uống cha.
SELECT * FROM fn_sales_delete_line(%(order_id)s::text, %(line_no)s::integer);