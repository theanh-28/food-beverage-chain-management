-- inventory.list_suppliers (R13).
-- Đầu vào: status?. Kết quả: supplier_id, name, phone, email, address, status.
SELECT * FROM vw_inventory_supplier
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY supplier_id;
