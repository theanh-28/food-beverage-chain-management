-- Fixture Inventory chạy trong schema test: hai chi nhánh và nhân viên tạo
-- điểm tựa FK, function quyền giả chỉ chấp nhận ca NHAP_HANG đã ấn định.
INSERT INTO chi_nhanh VALUES ('CN1','A','HN','01','2026-01-01','HOAT_DONG','NV1'),
                             ('CN2','B','HN','02','2026-01-01','HOAT_DONG','NV2');
INSERT INTO nhan_vien VALUES ('NV1','A','01','a@example.test','2026-01-01','DANG_LAM','NV',1,'CN1',NULL),
                             ('NV2','B','02','b@example.test','2026-01-01','DANG_LAM','NV',1,'CN2',NULL);

-- Chữ ký do HR cung cấp. Chỉ dùng trong schema test để kiểm tra tham số và rollback.
CREATE FUNCTION fn_check_employee_permission(text,text,text,timestamptz)
RETURNS TABLE(allowed boolean, reason_code text) LANGUAGE sql AS $$
    SELECT ok, CASE WHEN NOT ok THEN 'NO_ACTIVE_ASSIGNMENT'::text END
    FROM (SELECT $1='NV1' AND $2='NHAP_HANG' AND $3='CN1'
                 AND $4 >= timestamptz '2026-11-01 08:00+07'
                 AND $4 < timestamptz '2026-11-01 09:00+07' AS ok) AS decision;
$$;
