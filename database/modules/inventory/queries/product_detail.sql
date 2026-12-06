-- Tra cứu thông tin sản phẩm và công thức nguyên liệu (R5, R12).
SELECT p.*, c.ma_nl AS ingredient_id, c.dinh_luong AS quantity, n.don_vi_tinh AS unit
FROM vw_inventory_product p
-- Vẫn trả thông tin sản phẩm ngay cả khi chưa có công thức.
LEFT JOIN cong_thuc c ON c.ma_sp = p.product_id
LEFT JOIN nguyen_lieu n USING (ma_nl)
WHERE p.product_id = %(product_id)s ORDER BY c.ma_nl;
