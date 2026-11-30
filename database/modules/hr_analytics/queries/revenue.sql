-- analytics.revenue (R15): báo cáo số tiền từ Sales theo ngày, chi nhánh hoặc kênh bán.
SELECT * FROM fn_hr_revenue(%(branch_id)s, %(date_from)s, %(date_to)s, %(group_by)s)
ORDER BY period, branch_id, sales_channel;
