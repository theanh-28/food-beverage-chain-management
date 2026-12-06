-- Chức năng hr.employee_detail: đọc một hồ sơ nhân viên và quan hệ quản lý.
-- Yêu cầu R2/R3: trả thông tin cá nhân, chi nhánh, cấp trên; quy tắc B02
-- dùng danh sách quyền này khi kiểm quyền bán hoặc nhập hàng.
-- Đầu vào employee_id; kết quả gồm một dòng hồ sơ, manager_name, branch_name
-- và mảng permissions được lấy từ nhan_vien_quyen, sắp theo mã quyền.
-- LEFT JOIN giữ nhân viên gốc không có cấp trên; truy vấn không ghi dữ liệu.
SELECT e.*, manager.name AS manager_name, b.name AS branch_name,
       ARRAY(SELECT q.quyen_thao_tac FROM nhan_vien_quyen q
             WHERE q.ma_nv = e.employee_id ORDER BY q.quyen_thao_tac) AS permissions
FROM vw_hr_employee e
JOIN vw_hr_branch b USING (branch_id)
LEFT JOIN vw_hr_employee manager ON manager.employee_id = e.manager_id
WHERE e.employee_id = %(employee_id)s;
