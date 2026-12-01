-- inventory.list_stock (R15,B07,B13).
-- Đầu vào: branch_id?. Kết quả: branch_id, ingredient_id, unit, quantity_received, quantity_consumed, quantity_remaining, minimum_threshold, below_threshold.
-- Dùng chung lượng tiêu hao của các dòng bán đã hoàn tất từ Sales.
SELECT * FROM vw_inventory_stock
WHERE %(branch_id)s::text IS NULL OR branch_id = %(branch_id)s
ORDER BY branch_id, ingredient_id;
