-- inventory.create_receipt (R13-R14,B02,B05,B12).
-- Đầu vào: receipt:json, lines:lines. Kết quả: receipt_id, received_at, line_count, lines:json.
-- HR xác nhận quyền và ca làm trước khi ghi cả phiếu.
SELECT * FROM fn_inventory_create_receipt(%(receipt)s::jsonb, %(lines)s::jsonb);
