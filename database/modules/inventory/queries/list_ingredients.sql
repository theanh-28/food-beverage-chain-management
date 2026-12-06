-- Tra cứu danh mục nguyên liệu và đơn vị tính (R11).
-- Nếu không truyền trạng thái, lấy cả nguyên liệu đang dùng và ngừng dùng.
SELECT * FROM vw_inventory_ingredient
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY ingredient_id;
