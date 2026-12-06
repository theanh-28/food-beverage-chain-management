-- Chức năng inventory.list_receipts: tra thông tin chung của phiếu nhập (R14).
-- branch_id, date_from, date_to là bộ lọc tùy chọn; NULL bỏ từng giới hạn.
-- Kết quả từ vw_inventory_receipt gồm mã phiếu, thời điểm, nhà cung cấp,
-- chi nhánh, nhân viên nhận và ghi chú; không gồm dòng chi tiết.
-- Ngày Việt Nam dùng cận trên nửa mở để nhận đủ các thời điểm của date_to.
SELECT * FROM vw_inventory_receipt
WHERE (%(branch_id)s::text IS NULL OR branch_id = %(branch_id)s)
  AND (%(date_from)s::date IS NULL OR received_at >= (%(date_from)s::date::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh'))
  AND (%(date_to)s::date IS NULL OR received_at < ((%(date_to)s::date + 1)::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh'))
ORDER BY received_at DESC, receipt_id;
