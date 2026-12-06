-- Chức năng hr.list_branches: đọc chi nhánh và mã người phụ trách (yêu cầu R1).
-- Đầu vào status là bộ lọc trạng thái tùy chọn; NULL trả mọi chi nhánh.
-- Kết quả là các dòng vw_hr_branch, sắp theo mã chi nhánh; không ghi dữ liệu.
SELECT * FROM vw_hr_branch
WHERE %(status)s::text IS NULL OR status = %(status)s
ORDER BY branch_id;
