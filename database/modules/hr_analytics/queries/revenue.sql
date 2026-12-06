-- Thống kê doanh thu từ các đơn đã thanh toán (R15).
-- Doanh thu là số tiền phải trả sau giảm giá, tính theo ngày thanh toán.
-- Có thể tổng hợp theo ngày, chi nhánh hoặc kênh bán.
SELECT * FROM fn_hr_revenue(%(branch_id)s, %(date_from)s, %(date_to)s, %(group_by)s)
ORDER BY period, branch_id, sales_channel;
