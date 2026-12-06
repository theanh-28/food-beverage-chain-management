-- Tra cứu hồ sơ một nhân viên cùng chi nhánh, cấp trên và danh sách quyền (R2, R3).
-- Dùng LEFT JOIN để vẫn trả về nhân viên gốc chưa có cấp trên.
SELECT e.*, manager.name AS manager_name, b.name AS branch_name,
       ARRAY(SELECT q.quyen_thao_tac FROM nhan_vien_quyen q
             WHERE q.ma_nv = e.employee_id ORDER BY q.quyen_thao_tac) AS permissions
FROM vw_hr_employee e
JOIN vw_hr_branch b USING (branch_id)
LEFT JOIN vw_hr_employee manager ON manager.employee_id = e.manager_id
WHERE e.employee_id = %(employee_id)s;
