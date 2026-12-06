-- Duyệt cây quản lý từ nhân viên được chọn hoặc từ mọi nút gốc (R3).
WITH RECURSIVE tree(employee_id, manager_id, depth, path) AS (
    -- Bắt đầu ở cấp 0; mỗi đường dẫn chứa mã của nhân viên gốc.
    SELECT employee_id, manager_id, 0, ARRAY[employee_id::text]
    FROM vw_hr_employee
    WHERE employee_id = %(employee_id)s OR (%(employee_id)s::text IS NULL AND manager_id IS NULL)
    UNION ALL
    -- Tìm cấp dưới trực tiếp của mỗi nhân viên rồi tăng độ sâu của cây.
    SELECT e.employee_id, e.manager_id, t.depth + 1, t.path || e.employee_id::text
    FROM tree t JOIN vw_hr_employee e ON e.manager_id = t.employee_id
    -- Không duyệt lại nhân viên đã xuất hiện trên đường dẫn để tránh chu trình.
    WHERE NOT e.employee_id = ANY(t.path)
)
SELECT * FROM tree ORDER BY path;
