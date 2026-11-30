SELECT * FROM vw_inventory_product
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY product_id;
