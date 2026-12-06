-- Chức năng inventory.list_stock: đọc tồn và ngưỡng theo chi nhánh/nguyên liệu (R15).
-- Quy tắc B07/B13: tồn suy diễn từ phiếu nhập trừ tiêu hao của dòng bán
-- thuộc đơn HOAN_TAT, gồm topping; bảng ton chỉ lưu ngưỡng.
-- Đầu vào branch_id tùy chọn; NULL trả mọi chi nhánh.
-- Kết quả từ vw_inventory_stock gồm mã chi nhánh/nguyên liệu, unit, lượng
-- nhập, tiêu hao, còn lại, ngưỡng và cờ dưới ngưỡng. Không cộng lẫn g với ml.
SELECT * FROM vw_inventory_stock
WHERE %(branch_id)s::text IS NULL OR branch_id = %(branch_id)s
ORDER BY branch_id, ingredient_id;
