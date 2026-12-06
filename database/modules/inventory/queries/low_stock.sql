-- Chức năng inventory.low_stock: liệt kê cặp dưới ngưỡng tồn (R15/B13).
-- Đầu vào branch_id tùy chọn; NULL xét mọi chi nhánh. Kết quả có cùng các
-- cột với inventory.list_stock nhưng chỉ hàng below_threshold = true.
-- vw_inventory_stock dùng tiêu hao từ đơn HOAN_TAT; khi chưa cấu hình ton,
-- ngưỡng mặc định là 0 và chỉ cảnh báo nếu tồn nhỏ hơn 0 (quyết định D2-02).
SELECT * FROM vw_inventory_stock
WHERE below_threshold AND (%(branch_id)s::text IS NULL OR branch_id = %(branch_id)s)
ORDER BY branch_id, ingredient_id;
