-- hr.save_branch (R1, B02): tạo/sửa chi nhánh và người phụ trách trong một giao dịch.
SELECT * FROM fn_hr_save_branch(%(branch)s::jsonb);
