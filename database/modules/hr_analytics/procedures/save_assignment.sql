-- hr.save_assignment (R4, B04): tạo/sửa ca và trả số phân công.
-- Input: assignment JSONB. Output: vw_hr_assignment; function chặn chồng ca mọi chi nhánh.
SELECT * FROM fn_hr_save_assignment(%(assignment)s::jsonb);
