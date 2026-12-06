-- Thay toàn bộ công thức nguyên liệu của sản phẩm (R12).
-- Không thay đổi công thức sau khi sản phẩm đã phát sinh dòng bán (B07, B13).
-- Công thức cũ và mới được thay thế trong cùng giao dịch.
SELECT * FROM fn_inventory_save_recipe(%(product_id)s, %(lines)s::jsonb);
