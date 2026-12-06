-- Tạo hoặc cập nhật danh mục sản phẩm (R5).
-- Không cho phép thay đổi tên, kích cỡ hoặc loại của sản phẩm đã có dòng bán (B13).
-- Giá danh mục có thể thay đổi nhưng giá đã chốt của giao dịch vẫn được giữ (B07).
SELECT * FROM fn_inventory_save_product(%(product)s::jsonb);
