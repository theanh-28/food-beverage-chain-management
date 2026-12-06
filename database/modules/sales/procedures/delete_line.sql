-- Chức năng sales.delete_line: xóa một dòng món của đơn (yêu cầu R7).
-- Quy tắc B06: không xóa đồ uống còn topping con, phải xóa topping trước.
-- Quy tắc B11: chỉ xóa ở đơn NHAP chưa thanh toán.
-- Đầu vào order_id và line_no; kết quả là mã đơn, số dòng và cờ deleted.
-- Function khóa đơn trước khi kiểm trạng thái và dòng con.
SELECT * FROM fn_sales_delete_line(%(order_id)s::text, %(line_no)s::integer);
