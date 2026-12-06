-- Thêm món hoặc topping vào đơn hàng nháp chưa thanh toán (R7, B11).
-- Topping phải gắn trực tiếp với một dòng đồ uống trong cùng đơn (B06).
-- Đơn giá hiện tại được lưu vào dòng bán và chốt lại khi xác nhận đơn (B07).
SELECT * FROM fn_sales_add_line(
    %(order_id)s::text, %(product_id)s::text, %(quantity)s::integer,
    %(parent_line)s::integer, %(note)s::text
);
