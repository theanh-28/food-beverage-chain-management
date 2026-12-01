-- inventory.save_recipe (R12,B05,B07,B13).
-- Đầu vào: product_id, lines:lines. Kết quả: product_id, line_count, updated:boolean.
SELECT * FROM fn_inventory_save_recipe(%(product_id)s, %(lines)s::jsonb);
