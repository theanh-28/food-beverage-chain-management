-- inventory.list_products (R5,B05).
-- Đầu vào: status?. Kết quả: product_id, name, size, type, price, status.
SELECT * FROM vw_inventory_product
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY product_id;
