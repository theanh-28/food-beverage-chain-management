-- hr.list_branches (R1): trả danh sách chi nhánh, lọc theo trạng thái nếu có.
SELECT * FROM vw_hr_branch
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY branch_id;
