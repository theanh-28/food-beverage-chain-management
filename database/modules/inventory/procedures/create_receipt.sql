-- Tạo phiếu nhập và các dòng nguyên liệu trong cùng giao dịch (R13, R14).
-- Nhân viên phải có quyền nhập hàng và ca làm việc hợp lệ (B02).
-- Số lượng phải dương, đơn giá không âm, không trùng nguyên liệu (B05, B12).
-- Nếu một dòng không hợp lệ, toàn bộ phiếu nhập bị hoàn tác.
SELECT * FROM fn_inventory_create_receipt(%(receipt)s::jsonb, %(lines)s::jsonb);
