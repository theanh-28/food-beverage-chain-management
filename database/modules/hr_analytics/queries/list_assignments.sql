-- Tra cứu ca làm việc đã phân công cho nhân viên (R4).
-- Có thể lọc theo nhân viên, chi nhánh và ngày làm việc; tham số NULL bỏ qua bộ lọc tương ứng.
SELECT * FROM vw_hr_assignment
WHERE (%(branch_id)s::text IS NULL OR branch_id = %(branch_id)s)
  AND (%(employee_id)s::text IS NULL OR employee_id = %(employee_id)s)
  AND (%(work_date)s::date IS NULL OR work_date = %(work_date)s)
ORDER BY work_date, start_time, employee_id;
