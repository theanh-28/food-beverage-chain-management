-- Tra cứu tồn kho và ngưỡng cảnh báo theo chi nhánh, nguyên liệu (R15).
-- Tồn được tính từ lượng nhập trừ tiêu hao của đơn đã hoàn tất (B07, B13).
SELECT * FROM vw_inventory_stock
WHERE %(branch_id)s::text IS NULL OR branch_id = %(branch_id)s
ORDER BY branch_id, ingredient_id;
