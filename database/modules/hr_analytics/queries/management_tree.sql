-- hr.management_tree (R3, B03): trả cây từ nhân viên được chọn, hoặc từ mọi gốc khi mã là NULL.
-- Input: employee_id?. Output: employee_id, manager_id, depth, path; chỉ đọc.
-- Recursive CTE bắt đầu từ nút gốc rồi đi theo FK tự tham chiếu ma_nv_cap_tren.
WITH RECURSIVE tree(employee_id, manager_id, depth, path) AS (
    -- Mỗi gốc có depth=0 và path bắt đầu bằng mã của chính nó.
    SELECT employee_id, manager_id, 0, ARRAY[employee_id::text]
    FROM vw_hr_employee
    WHERE employee_id = %(employee_id)s OR (%(employee_id)s::text IS NULL AND manager_id IS NULL)
    UNION ALL
    SELECT e.employee_id, e.manager_id, t.depth + 1, t.path || e.employee_id::text
    FROM tree t JOIN vw_hr_employee e ON e.manager_id = t.employee_id
    -- Chặn quay lại mã đã có trong path nếu dữ liệu cũ có vòng.
    WHERE NOT e.employee_id = ANY(t.path)
)
SELECT * FROM tree ORDER BY path;
