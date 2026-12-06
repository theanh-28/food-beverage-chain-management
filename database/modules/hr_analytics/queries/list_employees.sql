-- Chức năng hr.list_employees: đọc hồ sơ nhân viên từ vw_hr_employee (R2/R3).
-- Đầu vào branch_id tùy chọn; NULL trả nhân viên của mọi chi nhánh.
-- Kết quả gồm mã, hồ sơ, chi nhánh và cấp trên; sắp theo mã nhân viên.
SELECT * FROM vw_hr_employee
WHERE %(branch_id)s::text IS NULL OR branch_id = %(branch_id)s
ORDER BY employee_id;
