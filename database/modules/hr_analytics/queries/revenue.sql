-- analytics.revenue (R15): báo cáo số tiền từ Sales theo ngày, chi nhánh hoặc kênh bán.
-- Input: branch_id?, date_from, date_to, group_by; output period/branch/channel/revenue.
-- Chỉ đơn đã thanh toán; fn_hr_revenue dùng fn_calculate_order_totals sau giảm giá.
SELECT * FROM fn_hr_revenue(%(branch_id)s, %(date_from)s, %(date_to)s, %(group_by)s)
ORDER BY period, branch_id, sales_channel;
