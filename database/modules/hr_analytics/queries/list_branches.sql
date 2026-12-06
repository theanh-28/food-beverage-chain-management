-- Tra cứu danh sách chi nhánh và người phụ trách (R1).
-- Nếu không truyền trạng thái, lấy tất cả chi nhánh.
SELECT * FROM vw_hr_branch
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY branch_id;
