-- Chức năng hr.management_tree: đọc cây cấp trên/nhân viên (yêu cầu R3).
-- Quy tắc B03: quan hệ quản lý không có chu trình; function lưu nhân viên
-- kiểm điều đó khi ghi, truy vấn này chỉ đi theo quan hệ đã có.
-- Đầu vào employee_id chọn gốc; NULL bắt đầu từ mọi gốc và trả cả hậu duệ.
-- Kết quả gồm employee_id, manager_id, depth và path theo thứ tự cây.
-- Recursive CTE đi từ gốc đến con qua ma_nv_cap_tren, không ghi dữ liệu.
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
