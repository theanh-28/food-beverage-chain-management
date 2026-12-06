-- hr.save_branch (R1, B02): tạo/sửa chi nhánh và người phụ trách trong một giao dịch.
-- Input: branch JSONB. Output: vw_hr_branch; function từ chối manager sai chi nhánh/trạng thái.
SELECT * FROM fn_hr_save_branch(%(branch)s::jsonb);
