-- Tạo hoặc cập nhật danh mục nguyên liệu (R11).
-- Không cho phép đổi đơn vị tính sau khi nguyên liệu đã phát sinh phiếu nhập, công thức hoặc ngưỡng tồn (B13).
-- Khi cập nhật, trường không được truyền vào sẽ giữ giá trị cũ.
SELECT * FROM fn_inventory_save_ingredient(%(ingredient)s::jsonb);
