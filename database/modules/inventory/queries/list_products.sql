-- Tra cứu danh mục sản phẩm, loại, kích cỡ và giá bán (R5).
-- Nếu không truyền trạng thái, lấy tất cả sản phẩm.
SELECT * FROM vw_inventory_product
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY product_id;
