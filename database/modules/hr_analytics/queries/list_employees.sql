SELECT * FROM vw_hr_employee
WHERE %(branch_id)s::text IS NULL OR branch_id = %(branch_id)s
ORDER BY employee_id;
