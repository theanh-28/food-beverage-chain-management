-- Tra cứu danh mục nhà cung cấp (R13).
-- Nếu không truyền trạng thái, lấy cả nhà cung cấp đang hợp tác và ngừng hợp tác.
SELECT * FROM vw_inventory_supplier
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY supplier_id;
