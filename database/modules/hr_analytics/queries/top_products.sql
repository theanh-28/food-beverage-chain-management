-- Xếp hạng sản phẩm theo số lượng bán của các đơn đã thanh toán (R15).
-- Tiền hàng theo sản phẩm là giá trị trước giảm giá, tính từ đơn giá chốt (B07).
SELECT * FROM fn_hr_top_products(%(branch_id)s, %(date_from)s, %(date_to)s)
ORDER BY rank, product_id;
