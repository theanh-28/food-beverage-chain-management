-- Chức năng inventory.list_suppliers: đọc danh mục nhà cung cấp (R13).
-- Đầu vào status tùy chọn; NULL trả cả nhà cung cấp đang/ngừng hợp tác.
-- Kết quả từ vw_inventory_supplier gồm mã, liên hệ, địa chỉ và trạng thái.
SELECT * FROM vw_inventory_supplier
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY supplier_id;
