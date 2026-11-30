SELECT * FROM vw_inventory_ingredient
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY ingredient_id;
