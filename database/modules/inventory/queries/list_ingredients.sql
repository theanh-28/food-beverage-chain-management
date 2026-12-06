-- Chức năng inventory.list_ingredients: đọc danh mục nguyên liệu (R11).
-- Đầu vào status tùy chọn; NULL trả cả nguyên liệu đang/ngừng dùng.
-- Kết quả từ vw_inventory_ingredient gồm mã, tên, đơn vị, bảo quản và trạng thái.
SELECT * FROM vw_inventory_ingredient
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY ingredient_id;
