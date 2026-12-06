-- Chức năng inventory.save_supplier: tạo hoặc sửa nhà cung cấp (R13).
-- Đầu vào supplier JSONB; trường vắng giữ giá trị cũ, email có thể NULL.
-- Kết quả là dòng nhà cung cấp qua vw_inventory_supplier. Function kiểm
-- kiểu/độ dài và ghi danh mục; trạng thái HOP_TAC mới được dùng cho phiếu mới.
SELECT * FROM fn_inventory_save_supplier(%(supplier)s::jsonb);
