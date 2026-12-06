-- Chức năng inventory.save_ingredient: tạo hoặc sửa danh mục nguyên liệu (R11).
-- Quy tắc B13: không đổi đơn vị của nguyên liệu đã dùng trong phiếu nhập,
-- công thức hoặc ngưỡng tồn, để số liệu lịch sử vẫn cùng đơn vị.
-- Đầu vào ingredient JSONB; trường vắng giữ giá trị cũ, NULL chỉ hợp lệ cho
-- cột cho phép. Kết quả là dòng nguyên liệu đã lưu qua vw_inventory_ingredient.
SELECT * FROM fn_inventory_save_ingredient(%(ingredient)s::jsonb);
