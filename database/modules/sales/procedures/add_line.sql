-- sales.add_line: khóa đơn, kiểm loại sản phẩm/topping và chốt giá hiện tại.
-- Input: order_id, product_id, quantity, parent_line?, note?. Output: dòng mới.
-- R7/B06/B11; chỉ ghi đơn NHAP chưa trả, topping phải có đồ uống cha cùng đơn.
SELECT * FROM fn_sales_add_line(
    %(order_id)s::text, %(product_id)s::text, %(quantity)s::integer,
    %(parent_line)s::integer, %(note)s::text
);
