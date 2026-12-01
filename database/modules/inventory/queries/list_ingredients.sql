-- inventory.list_ingredients (R11).
-- Đầu vào: status?. Kết quả: ingredient_id, name, unit, storage, status.
SELECT * FROM vw_inventory_ingredient
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY ingredient_id;
