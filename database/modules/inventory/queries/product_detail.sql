-- Chức năng inventory.product_detail: đọc sản phẩm cùng công thức (R5/R12).
-- Quy tắc B07: định lượng công thức là nguồn tính tiêu hao khi đơn hoàn tất;
-- truy vấn này không tự tính hoặc ghi lượng tồn.
-- Đầu vào product_id; kết quả gồm trường sản phẩm và từng ingredient_id,
-- quantity, unit. LEFT JOIN vẫn trả sản phẩm chưa có công thức với cột dòng NULL.
SELECT p.*, c.ma_nl AS ingredient_id, c.dinh_luong AS quantity, n.don_vi_tinh AS unit
FROM vw_inventory_product p
LEFT JOIN cong_thuc c ON c.ma_sp = p.product_id
LEFT JOIN nguyen_lieu n USING (ma_nl)
WHERE p.product_id = %(product_id)s ORDER BY c.ma_nl;
