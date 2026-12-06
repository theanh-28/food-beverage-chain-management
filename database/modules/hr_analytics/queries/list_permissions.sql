-- Tra cứu quyền thao tác đã cấp cho nhân viên (R2).
-- Danh sách quyền được dùng để kiểm tra quyền bán và nhập hàng (B02).
SELECT ma_nv AS employee_id, quyen_thao_tac AS permission FROM nhan_vien_quyen
WHERE ma_nv = %(employee_id)s ORDER BY permission;
