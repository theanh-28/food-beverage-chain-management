-- sales.add_line: khóa đơn, kiểm loại sản phẩm/topping và chốt giá hiện tại.
SELECT * FROM fn_sales_add_line(
    %(order_id)s::text, %(product_id)s::text, %(quantity)s::integer,
    %(parent_line)s::integer, %(note)s::text
);