-- Tra cứu thông tin chung và các dòng chi tiết của một phiếu nhập (R13, R14).
-- Trả về mảng rỗng nếu phiếu chưa có dòng nguyên liệu nào.
SELECT r.*, coalesce(d.lines, '[]'::jsonb) AS lines
FROM vw_inventory_receipt r LEFT JOIN vw_inventory_receipt_lines d USING (receipt_id)
WHERE r.receipt_id = %(receipt_id)s;
