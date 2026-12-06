-- inventory.list_receipts (R13,B02).
-- Đầu vào: branch_id?, date_from?, date_to?. Kết quả: receipt_id, received_at, supplier_id, branch_id, employee_id, note.
SELECT * FROM vw_inventory_receipt
WHERE (%(branch_id)s::text IS NULL OR branch_id = %(branch_id)s)
  AND (%(date_from)s::date IS NULL OR received_at >= (%(date_from)s::date::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh'))
  AND (%(date_to)s::date IS NULL OR received_at < ((%(date_to)s::date + 1)::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh'))
ORDER BY received_at DESC, receipt_id;
