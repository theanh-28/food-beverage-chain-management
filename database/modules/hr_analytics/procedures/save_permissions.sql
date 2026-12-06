-- hr.save_permissions (R2, B02): thay tập quyền từ mảng JSON trong một giao dịch.
SELECT * FROM fn_hr_save_permissions(%(employee_id)s, %(permissions)s::jsonb);
