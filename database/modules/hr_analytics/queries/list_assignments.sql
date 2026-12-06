-- Chức năng hr.list_assignments: tra ca đã phân công (yêu cầu R4).
-- Quy tắc B04 về giờ ca/chồng ca được kiểm khi ghi, không phải bởi truy vấn này.
-- employee_id, branch_id và work_date là bộ lọc tùy chọn; từng NULL bỏ bộ lọc.
-- Kết quả từ vw_hr_assignment gồm nhân viên, số ca, ngày, giờ, nhiệm vụ và chi nhánh.
SELECT * FROM vw_hr_assignment
WHERE (%(branch_id)s::text IS NULL OR branch_id = %(branch_id)s)
  AND (%(employee_id)s::text IS NULL OR employee_id = %(employee_id)s)
  AND (%(work_date)s::date IS NULL OR work_date = %(work_date)s)
ORDER BY work_date, start_time, employee_id;
