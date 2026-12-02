-- inventory.save_ingredient (R11,B11-B13).
-- Đầu vào: ingredient:json. Kết quả: ingredient đã lưu.
SELECT * FROM fn_inventory_save_ingredient(%(ingredient)s::jsonb);
