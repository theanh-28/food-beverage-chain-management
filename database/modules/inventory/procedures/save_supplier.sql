-- inventory.save_supplier (R13,B11).
-- Đầu vào: supplier:json. Kết quả: supplier đã lưu.
SELECT * FROM fn_inventory_save_supplier(%(supplier)s::jsonb);
