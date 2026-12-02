-- inventory.update_threshold (R15,B05).
-- Đầu vào: branch_id, ingredient_id, minimum_threshold. Kết quả: cặp tồn và ngưỡng mới.
SELECT * FROM fn_inventory_set_threshold(%(branch_id)s, %(ingredient_id)s, %(minimum_threshold)s);
