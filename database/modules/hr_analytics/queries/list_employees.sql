-- Tra cứu nhân viên cùng chi nhánh và cấp trên (R2, R3).
-- Nếu không truyền mã chi nhánh, lấy nhân viên của mọi chi nhánh.
SELECT * FROM vw_hr_employee
WHERE %(branch_id)s::text IS NULL OR branch_id = %(branch_id)s
ORDER BY employee_id;
