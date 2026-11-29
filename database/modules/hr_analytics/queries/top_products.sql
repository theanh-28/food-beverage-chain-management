SELECT * FROM fn_hr_top_products(%(branch_id)s, %(date_from)s, %(date_to)s)
ORDER BY rank, product_id;
