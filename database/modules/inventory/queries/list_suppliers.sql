SELECT * FROM vw_inventory_supplier
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY supplier_id;
