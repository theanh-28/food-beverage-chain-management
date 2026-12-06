-- Tạo hoặc cập nhật hồ sơ nhân viên và quan hệ cấp trên (R2, R3).
-- Không cho phép tự quản lý hoặc tạo chu trình quản lý (B03).
-- Khi cập nhật, trường không được truyền vào sẽ giữ giá trị cũ.
SELECT * FROM fn_hr_save_employee(%(employee)s::jsonb);
