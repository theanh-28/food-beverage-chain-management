SELECT * FROM vw_inventory_stock
WHERE below_threshold AND (%(branch_id)s::text IS NULL OR branch_id = %(branch_id)s)
ORDER BY branch_id, ingredient_id;
