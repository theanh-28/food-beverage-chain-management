-- sales.update_line: chỉ cập nhật dòng của đơn nháp chưa thanh toán.
SELECT * FROM fn_sales_update_line(
    %(order_id)s::text, %(line_no)s::integer, %(quantity)s::integer, %(note)s::text
);