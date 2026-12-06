-- Chức năng analytics.revenue: báo cáo doanh thu (yêu cầu R15).
-- Đầu vào branch_id tùy chọn; date_from/date_to là kỳ gồm hai đầu;
-- group_by chọn nhóm theo ngày, chi nhánh hoặc kênh bán.
-- Kết quả gồm chiều nhóm tương ứng và revenue. fn_hr_revenue chỉ lấy đơn
-- đã thanh toán, gọi fn_calculate_order_totals để trừ giảm giá đúng contract.
SELECT * FROM fn_hr_revenue(%(branch_id)s, %(date_from)s, %(date_to)s, %(group_by)s)
ORDER BY period, branch_id, sales_channel;
