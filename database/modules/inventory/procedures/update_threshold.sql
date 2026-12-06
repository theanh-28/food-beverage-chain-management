-- Cấu hình ngưỡng cảnh báo tồn cho từng chi nhánh và nguyên liệu (R15).
-- Chỉ lưu ngưỡng không âm, không lưu số lượng tồn tính toán (B05).
SELECT * FROM fn_inventory_set_threshold(%(branch_id)s, %(ingredient_id)s, %(minimum_threshold)s);
