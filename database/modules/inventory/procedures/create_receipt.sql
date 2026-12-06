-- Chức năng inventory.create_receipt: tạo phiếu nhập với nhiều dòng nguyên liệu.
-- Yêu cầu R13/R14: liên kết nhà cung cấp, chi nhánh, nhân viên và chi tiết nhập.
-- Quy tắc B02: nhân viên cần quyền NHAP_HANG và ca đúng chi nhánh/thời điểm.
-- Quy tắc B05/B12: số lượng dương, đơn giá không âm; một nguyên liệu chỉ có
-- một dòng trong phiếu. Đầu vào receipt JSONB và lines JSONB không rỗng.
-- Kết quả gồm receipt_id do sequence cấp, received_at, line_count và lines.
-- fn_inventory_create_receipt kiểm danh mục, khóa hàng rồi ghi chung một giao dịch;
-- một dòng lỗi làm toàn phiếu bị hoàn tác, số sequence đã dùng không thu hồi.
SELECT * FROM fn_inventory_create_receipt(%(receipt)s::jsonb, %(lines)s::jsonb);
