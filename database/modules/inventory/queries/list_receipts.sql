-- Tra cứu thông tin chung của các phiếu nhập hàng (R14).
-- Tham số NULL bỏ qua bộ lọc tương ứng; ngày lọc theo múi giờ Việt Nam với cận trên nửa mở.
SELECT * FROM vw_inventory_receipt
WHERE (%(branch_id)s::text IS NULL OR branch_id = %(branch_id)s)
  AND (%(date_from)s::date IS NULL OR received_at >= (%(date_from)s::date::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh'))
  AND (%(date_to)s::date IS NULL OR received_at < ((%(date_to)s::date + 1)::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh'))
ORDER BY received_at DESC, receipt_id;
