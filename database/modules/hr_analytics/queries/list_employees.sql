-- hr.list_employees (R2): lọc theo mã chi nhánh, NULL lấy toàn bộ.
SELECT * FROM vw_hr_employee
WHERE %(branch_id)s::text IS NULL OR branch_id = %(branch_id)s
ORDER BY employee_id;
