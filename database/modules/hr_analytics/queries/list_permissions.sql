-- Chức năng hr.list_permissions: đọc các quyền được cấp cho một nhân viên.
-- Yêu cầu R2: quản lý quyền; quy tắc B02 dùng quyền chính xác khi kiểm thao tác.
-- Đầu vào employee_id; kết quả là các cặp employee_id/permission, có thứ tự.
SELECT ma_nv AS employee_id, quyen_thao_tac AS permission FROM nhan_vien_quyen
WHERE ma_nv = %(employee_id)s ORDER BY permission;
