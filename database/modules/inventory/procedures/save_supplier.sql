-- Tạo hoặc cập nhật danh mục nhà cung cấp (R13).
-- Khi cập nhật, trường không được truyền vào sẽ giữ giá trị cũ; chỉ nhà cung cấp đang hợp tác mới được lập phiếu nhập.
SELECT * FROM fn_inventory_save_supplier(%(supplier)s::jsonb);
