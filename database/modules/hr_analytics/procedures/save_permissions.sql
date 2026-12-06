-- hr.save_permissions (R2, B02): thay tập quyền từ mảng JSON trong một giao dịch.
-- Input: employee_id, permissions JSONB array. Output: employee_id và permission_count.
SELECT * FROM fn_hr_save_permissions(%(employee_id)s, %(permissions)s::jsonb);
