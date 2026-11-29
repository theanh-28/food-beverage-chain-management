SELECT ma_nv AS employee_id, quyen_thao_tac AS permission FROM nhan_vien_quyen
WHERE ma_nv = %(employee_id)s ORDER BY permission;
