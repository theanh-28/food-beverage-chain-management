-- inventory.receipt_detail (R13-R14,B12).
-- Đầu vào: receipt_id. Kết quả: receipt_id, received_at, supplier/branch/employee/note, lines:json[] (ingredient_id, ingredient_name, unit, quantity, unit_price).
SELECT r.*, coalesce(d.lines, '[]'::jsonb) AS lines
FROM vw_inventory_receipt r LEFT JOIN vw_inventory_receipt_lines d USING (receipt_id)
WHERE r.receipt_id = %(receipt_id)s;
