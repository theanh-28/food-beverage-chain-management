-- Liệt kê nguyên liệu có lượng tồn thấp hơn ngưỡng cảnh báo (R15).
-- Nếu chưa cấu hình ngưỡng, hệ thống sử dụng giá trị mặc định bằng 0.
SELECT * FROM vw_inventory_stock
WHERE below_threshold AND (%(branch_id)s::text IS NULL OR branch_id = %(branch_id)s)
ORDER BY branch_id, ingredient_id;
