-- hr.save_assignment (R4, B04): tạo/sửa ca và trả số phân công.
SELECT * FROM fn_hr_save_assignment(%(assignment)s::jsonb);
