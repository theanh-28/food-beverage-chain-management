SELECT r.*, coalesce(d.lines, '[]'::jsonb) AS lines
FROM vw_inventory_receipt r LEFT JOIN vw_inventory_receipt_lines d USING (receipt_id)
WHERE r.receipt_id = %(receipt_id)s;
