-- Chức năng inventory.save_recipe: thay toàn bộ công thức của một sản phẩm (R12).
-- Quy tắc B05/B07/B13: định lượng dương và công thức đã dùng để tính tiêu hao
-- phải được bảo toàn sau dòng bán đầu tiên.
-- Đầu vào product_id và mảng lines JSONB không rỗng, mỗi nguyên liệu một lần.
-- Kết quả gồm product_id, line_count, updated. Function khóa sản phẩm rồi
-- kiểm lịch sử bán; xóa/chèn công thức trong cùng giao dịch hoặc từ chối toàn bộ.
SELECT * FROM fn_inventory_save_recipe(%(product_id)s, %(lines)s::jsonb);
