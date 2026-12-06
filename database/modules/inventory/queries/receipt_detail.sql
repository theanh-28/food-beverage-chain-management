-- Chức năng inventory.receipt_detail: đọc một phiếu và các dòng nhập (R13/R14).
-- Quy tắc B12: mỗi nguyên liệu chỉ xuất hiện một lần trong phiếu, do khóa
-- chính ghép của chi_tiet_nhap bảo vệ khi ghi; truy vấn chỉ đọc dữ liệu.
-- Đầu vào receipt_id. Kết quả gồm thông tin chung từ vw_inventory_receipt
-- và lines JSONB từ vw_inventory_receipt_lines; COALESCE trả mảng rỗng nếu
-- không có dòng. Mỗi dòng có mã/tên nguyên liệu, đơn vị, lượng và đơn giá.
SELECT r.*, coalesce(d.lines, '[]'::jsonb) AS lines
FROM vw_inventory_receipt r LEFT JOIN vw_inventory_receipt_lines d USING (receipt_id)
WHERE r.receipt_id = %(receipt_id)s;
