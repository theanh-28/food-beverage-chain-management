-- Chức năng inventory.save_product: tạo hoặc sửa danh mục sản phẩm (R5).
-- Quy tắc B05: giá không âm và đúng miền numeric. Quy tắc B13: sản phẩm đã
-- có dòng bán không được đổi tên, kích cỡ hoặc loại làm sai lịch sử.
-- Đầu vào product JSONB; trường vắng giữ giá trị cũ. Kết quả là sản phẩm
-- đã lưu qua vw_inventory_product; function khóa mã và hàng trước khi ghi.
SELECT * FROM fn_inventory_save_product(%(product)s::jsonb);
