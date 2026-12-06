-- Chức năng inventory.list_products: đọc danh mục sản phẩm (yêu cầu R5).
-- Đầu vào status là bộ lọc tùy chọn; NULL trả mọi trạng thái.
-- Kết quả từ vw_inventory_product gồm mã, tên, kích cỡ, loại, giá và trạng thái.
-- Quy tắc B05 về giá không âm được kiểm khi ghi, không phải bởi truy vấn này.
SELECT * FROM vw_inventory_product
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY product_id;
