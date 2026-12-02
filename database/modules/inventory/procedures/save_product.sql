-- inventory.save_product (R5,B05,B11,B13).
-- Đầu vào: product:json. Kết quả: product đã lưu.
SELECT * FROM fn_inventory_save_product(%(product)s::jsonb);
