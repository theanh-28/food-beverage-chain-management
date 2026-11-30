-- analytics.top_products (R15): trả xếp hạng theo số lượng của đơn đã thanh toán.
SELECT * FROM fn_hr_top_products(%(branch_id)s, %(date_from)s, %(date_to)s)
ORDER BY rank, product_id;
