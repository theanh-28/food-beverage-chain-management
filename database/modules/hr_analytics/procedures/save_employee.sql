-- hr.save_employee (R2/R3, B03): tạo/sửa hồ sơ nhân viên từ JSON.
-- Input: employee JSONB. Output: vw_hr_employee; function chặn chu trình quản lý.
SELECT * FROM fn_hr_save_employee(%(employee)s::jsonb);
