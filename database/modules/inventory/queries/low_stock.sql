-- inventory.low_stock (R15,B13).
-- Đầu vào: branch_id?. Kết quả: cùng cột list_stock, chỉ dòng dưới ngưỡng.
-- Dùng chung lượng tiêu hao của các dòng bán đã hoàn tất từ Sales.
SELECT * FROM vw_inventory_stock
WHERE below_threshold AND (%(branch_id)s::text IS NULL OR branch_id = %(branch_id)s)
ORDER BY branch_id, ingredient_id;
