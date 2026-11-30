-- hr.employee_detail (R2/R3): mã nhân viên cho biết hồ sơ, cấp trên, chi nhánh và quyền.
SELECT e.*, manager.name AS manager_name, b.name AS branch_name,
       ARRAY(SELECT q.quyen_thao_tac FROM nhan_vien_quyen q
             WHERE q.ma_nv = e.employee_id ORDER BY q.quyen_thao_tac) AS permissions
FROM vw_hr_employee e
JOIN vw_hr_branch b USING (branch_id)
LEFT JOIN vw_hr_employee manager ON manager.employee_id = e.manager_id
WHERE e.employee_id = %(employee_id)s;
