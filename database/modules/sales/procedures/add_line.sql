-- Chức năng sales.add_line: thêm món hoặc topping vào đơn (yêu cầu R7).
-- Quy tắc B06: topping có dòng đồ uống cha cùng đơn; đồ uống có số lượng 1.
-- Quy tắc B11: chỉ sửa đơn NHAP chưa thanh toán, giữ giá giao dịch theo dòng.
-- Đầu vào order_id, product_id, quantity; parent_line và note tùy chọn.
-- Kết quả là dòng mới cùng trạng thái đơn. Function khóa đơn/sản phẩm,
-- chốt giá danh mục vào don_gia_chot; trigger Inventory kiểm có công thức.
SELECT * FROM fn_sales_add_line(
    %(order_id)s::text, %(product_id)s::text, %(quantity)s::integer,
    %(parent_line)s::integer, %(note)s::text
);
