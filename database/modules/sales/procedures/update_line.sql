-- sales.update_line: chỉ cập nhật dòng của đơn nháp chưa thanh toán.
-- Input: order_id + line_no, quantity?, note?. Output: dòng sau cập nhật.
-- R7/B06/B11; NULL giữ giá trị cũ, giá chốt và sản phẩm không đổi.
SELECT * FROM fn_sales_update_line(
    %(order_id)s::text, %(line_no)s::integer, %(quantity)s::integer, %(note)s::text
);
