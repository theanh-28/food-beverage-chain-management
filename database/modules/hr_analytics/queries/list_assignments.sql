-- hr.list_assignments (R4): tra ca theo mã nhân viên, chi nhánh và ngày tùy chọn.
SELECT * FROM vw_hr_assignment
WHERE (%(branch_id)s::text IS NULL OR branch_id = %(branch_id)s)
  AND (%(employee_id)s::text IS NULL OR employee_id = %(employee_id)s)
  AND (%(work_date)s::date IS NULL OR work_date = %(work_date)s)
ORDER BY work_date, start_time, employee_id;
