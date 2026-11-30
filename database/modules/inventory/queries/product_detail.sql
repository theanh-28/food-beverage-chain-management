SELECT p.*, c.ma_nl AS ingredient_id, c.dinh_luong AS quantity, n.don_vi_tinh AS unit
FROM vw_inventory_product p
LEFT JOIN cong_thuc c ON c.ma_sp = p.product_id
LEFT JOIN nguyen_lieu n USING (ma_nl)
WHERE p.product_id = %(product_id)s ORDER BY c.ma_nl;
