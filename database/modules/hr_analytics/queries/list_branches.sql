SELECT * FROM vw_hr_branch
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY branch_id;
