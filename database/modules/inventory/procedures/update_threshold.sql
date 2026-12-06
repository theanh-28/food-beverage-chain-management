-- Chức năng inventory.update_threshold: cấu hình ngưỡng cảnh báo tồn (R15).
-- Quy tắc B05: ngưỡng phải không âm, đúng miền numeric(14,3).
-- Đầu vào branch_id, ingredient_id, minimum_threshold; kết quả trả mã cặp
-- và ngưỡng mới. fn_inventory_set_threshold ghi bảng ton, không ghi lượng tồn.
SELECT * FROM fn_inventory_set_threshold(%(branch_id)s, %(ingredient_id)s, %(minimum_threshold)s);
