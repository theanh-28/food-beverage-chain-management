-- analytics.top_products (R15): trả xếp hạng theo số lượng của đơn đã thanh toán.
-- Input: branch_id?, date_from?, date_to?. Output: sản phẩm, lượng, tiền hàng, rank.
-- Tiền hàng dùng giá chốt, không dùng giá hiện tại hay doanh thu sau giảm giá.
SELECT * FROM fn_hr_top_products(%(branch_id)s, %(date_from)s, %(date_to)s)
ORDER BY rank, product_id;
