SELECT * FROM fn_hr_revenue(%(branch_id)s, %(date_from)s, %(date_to)s, %(group_by)s)
ORDER BY period, branch_id, sales_channel;
