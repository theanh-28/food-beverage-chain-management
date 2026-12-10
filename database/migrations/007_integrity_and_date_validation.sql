-- Phase 2 (DB-01, DB-03, DB-04, DB-08): toàn vẹn dữ liệu bảng, mốc ngày HR và khoảng ngày.
-- Giữ khóa độc quyền trên các bảng liên quan trong suốt bước preflight và cài đặt ràng buộc.
LOCK TABLE chi_nhanh, nhan_vien, nha_cung_cap, nguyen_lieu, san_pham,
    phan_cong, phieu_nhap, don_hang IN ACCESS EXCLUSIVE MODE;

DO $$
DECLARE
    target record;
    invalid_count bigint;
    whitespace_pattern text := U&'[^[:space:]\0085\00A0\2007\202F]';
BEGIN
    -- F02: kiểm tra 15 cột văn bản bắt buộc không được rỗng hoặc chỉ chứa khoảng trắng.
    FOR target IN
        SELECT * FROM (VALUES
            ('chi_nhanh', 'ten_cn'),
            ('chi_nhanh', 'dia_chi_cn'),
            ('chi_nhanh', 'sdt_cn'),
            ('nhan_vien', 'ho_ten'),
            ('nhan_vien', 'sdt_nv'),
            ('nhan_vien', 'email_nv'),
            ('nhan_vien', 'chuc_vu'),
            ('nha_cung_cap', 'ten_ncc'),
            ('nha_cung_cap', 'sdt_ncc'),
            ('nha_cung_cap', 'dia_chi_ncc'),
            ('nguyen_lieu', 'ten_nl'),
            ('nguyen_lieu', 'don_vi_tinh'),
            ('san_pham', 'ten_mon'),
            ('san_pham', 'kich_co'),
            ('phan_cong', 'nhiem_vu')
        ) AS cols(table_name, column_name)
    LOOP
        EXECUTE format(
            'SELECT count(*) FROM %I WHERE NOT (%I ~ %L)',
            target.table_name, target.column_name, whitespace_pattern
        ) INTO invalid_count;
        IF invalid_count > 0 THEN
            RAISE EXCEPTION 'F02: %.% có % dòng rỗng hoặc chỉ chứa khoảng trắng',
                target.table_name, target.column_name, invalid_count;
        END IF;
    END LOOP;

    -- F01: kiểm tra miền giảm giá ở cấp bảng don_hang.
    SELECT count(*) INTO invalid_count FROM don_hang
    WHERE loai_giam = 'PHAN_TRAM' AND gia_tri_giam > 100;
    IF invalid_count > 0 THEN
        RAISE EXCEPTION 'F01 (ck_don_hang_percentage_range): don_hang có % dòng PHAN_TRAM > 100', invalid_count;
    END IF;

    SELECT count(*) INTO invalid_count FROM don_hang
    WHERE loai_giam = 'KHONG_GIAM' AND gia_tri_giam <> 0;
    IF invalid_count > 0 THEN
        RAISE EXCEPTION 'F01 (ck_don_hang_no_discount_zero): don_hang có % dòng KHONG_GIAM khác 0', invalid_count;
    END IF;

    -- F03: kiểm tra phân công trước ngày vào làm hoặc ngày khai trương chi nhánh.
    SELECT count(*) INTO invalid_count
    FROM phan_cong pc
    JOIN nhan_vien nv ON nv.ma_nv = pc.ma_nv
    WHERE pc.ngay_lam < nv.ngay_vao_lam;
    IF invalid_count > 0 THEN
        RAISE EXCEPTION 'F03 (B02/B04): phan_cong có % dòng trước ngày vào làm nhân viên', invalid_count;
    END IF;

    SELECT count(*) INTO invalid_count
    FROM phan_cong pc
    JOIN chi_nhanh cn ON cn.ma_cn = pc.ma_cn
    WHERE pc.ngay_lam < cn.ngay_khai_truong;
    IF invalid_count > 0 THEN
        RAISE EXCEPTION 'F03 (B02/B04): phan_cong có % dòng trước ngày khai trương chi nhánh', invalid_count;
    END IF;

    -- F03: kiểm tra đơn hàng và phiếu nhập có ngày nghiệp vụ trước ngày vào làm hoặc khai trương.
    SELECT count(*) INTO invalid_count
    FROM don_hang dh
    JOIN nhan_vien nv ON nv.ma_nv = dh.ma_nv_lap
    WHERE (dh.thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date < nv.ngay_vao_lam;
    IF invalid_count > 0 THEN
        RAISE EXCEPTION 'F03 (B02): don_hang có % dòng trước ngày vào làm nhân viên lập', invalid_count;
    END IF;

    SELECT count(*) INTO invalid_count
    FROM don_hang dh
    JOIN chi_nhanh cn ON cn.ma_cn = dh.ma_cn
    WHERE (dh.thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date < cn.ngay_khai_truong;
    IF invalid_count > 0 THEN
        RAISE EXCEPTION 'F03 (B02): don_hang có % dòng trước ngày khai trương chi nhánh', invalid_count;
    END IF;

    SELECT count(*) INTO invalid_count
    FROM phieu_nhap pn
    JOIN nhan_vien nv ON nv.ma_nv = pn.ma_nv_nhan
    WHERE (pn.thoi_diem_nhap AT TIME ZONE 'Asia/Ho_Chi_Minh')::date < nv.ngay_vao_lam;
    IF invalid_count > 0 THEN
        RAISE EXCEPTION 'F03 (B02): phieu_nhap có % dòng trước ngày vào làm nhân viên nhận', invalid_count;
    END IF;

    SELECT count(*) INTO invalid_count
    FROM phieu_nhap pn
    JOIN chi_nhanh cn ON cn.ma_cn = pn.ma_cn
    WHERE (pn.thoi_diem_nhap AT TIME ZONE 'Asia/Ho_Chi_Minh')::date < cn.ngay_khai_truong;
    IF invalid_count > 0 THEN
        RAISE EXCEPTION 'F03 (B02): phieu_nhap có % dòng trước ngày khai trương chi nhánh', invalid_count;
    END IF;
END;
$$;

-- F01: 2 CHECK giảm giá ở cấp bảng don_hang.
ALTER TABLE don_hang
ADD CONSTRAINT ck_don_hang_percentage_range
CHECK (loai_giam <> 'PHAN_TRAM' OR gia_tri_giam <= 100);

ALTER TABLE don_hang
ADD CONSTRAINT ck_don_hang_no_discount_zero
CHECK (loai_giam <> 'KHONG_GIAM' OR gia_tri_giam = 0);

-- F02: 15 CHECK văn bản bắt buộc không rỗng / không toàn khoảng trắng.
ALTER TABLE chi_nhanh ADD CONSTRAINT ck_chi_nhanh_ten_cn_nonempty
    CHECK (ten_cn ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE chi_nhanh ADD CONSTRAINT ck_chi_nhanh_dia_chi_cn_nonempty
    CHECK (dia_chi_cn ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE chi_nhanh ADD CONSTRAINT ck_chi_nhanh_sdt_cn_nonempty
    CHECK (sdt_cn ~ U&'[^[:space:]\0085\00A0\2007\202F]');

ALTER TABLE nhan_vien ADD CONSTRAINT ck_nhan_vien_ho_ten_nonempty
    CHECK (ho_ten ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE nhan_vien ADD CONSTRAINT ck_nhan_vien_sdt_nv_nonempty
    CHECK (sdt_nv ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE nhan_vien ADD CONSTRAINT ck_nhan_vien_email_nv_nonempty
    CHECK (email_nv ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE nhan_vien ADD CONSTRAINT ck_nhan_vien_chuc_vu_nonempty
    CHECK (chuc_vu ~ U&'[^[:space:]\0085\00A0\2007\202F]');

ALTER TABLE nha_cung_cap ADD CONSTRAINT ck_nha_cung_cap_ten_ncc_nonempty
    CHECK (ten_ncc ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE nha_cung_cap ADD CONSTRAINT ck_nha_cung_cap_sdt_ncc_nonempty
    CHECK (sdt_ncc ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE nha_cung_cap ADD CONSTRAINT ck_nha_cung_cap_dia_chi_ncc_nonempty
    CHECK (dia_chi_ncc ~ U&'[^[:space:]\0085\00A0\2007\202F]');

ALTER TABLE nguyen_lieu ADD CONSTRAINT ck_nguyen_lieu_ten_nl_nonempty
    CHECK (ten_nl ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE nguyen_lieu ADD CONSTRAINT ck_nguyen_lieu_don_vi_tinh_nonempty
    CHECK (don_vi_tinh ~ U&'[^[:space:]\0085\00A0\2007\202F]');

ALTER TABLE san_pham ADD CONSTRAINT ck_san_pham_ten_mon_nonempty
    CHECK (ten_mon ~ U&'[^[:space:]\0085\00A0\2007\202F]');
ALTER TABLE san_pham ADD CONSTRAINT ck_san_pham_kich_co_nonempty
    CHECK (kich_co ~ U&'[^[:space:]\0085\00A0\2007\202F]');

ALTER TABLE phan_cong ADD CONSTRAINT ck_phan_cong_nhiem_vu_nonempty
    CHECK (nhiem_vu ~ U&'[^[:space:]\0085\00A0\2007\202F]');

-- F03: cập nhật 4 function HR (giữ nguyên chữ ký, kiểu trả về và bảo toàn bản sửa 006).
CREATE OR REPLACE FUNCTION fn_hr_save_employee(data jsonb) RETURNS vw_hr_employee
LANGUAGE plpgsql AS $$
DECLARE
    e vw_hr_employee;
    old_start_date date;
BEGIN
    PERFORM fn_hr_validate_object(data, ARRAY['employee_id','name','phone','email','start_date',
        'status','role','salary','branch_id','manager_id'], ARRAY['salary']);
    -- Bảo toàn kiểm tra từ 006 trước khi numeric(14,2) làm tròn giá trị âm rất nhỏ thành 0.
    IF data ? 'salary' AND (data->>'salary')::numeric < 0 THEN
        RAISE EXCEPTION 'Giá trị lương âm';
    END IF;
    -- Tuần tự hóa các thay đổi cây quản lý, mốc ngày HR và người phụ trách.
    LOCK TABLE nhan_vien, chi_nhanh IN SHARE ROW EXCLUSIVE MODE;
    SELECT * INTO e FROM vw_hr_employee WHERE employee_id = data->>'employee_id';
    old_start_date := e.start_date;
    BEGIN
        e := jsonb_populate_record(e, data);
    EXCEPTION WHEN string_data_right_truncation OR numeric_value_out_of_range THEN
        RAISE EXCEPTION 'Thông tin nhân viên vượt giới hạn độ dài hoặc miền số';
    END;
    IF old_start_date IS NOT NULL AND e.start_date IS DISTINCT FROM old_start_date THEN
        IF EXISTS (SELECT FROM phan_cong WHERE ma_nv = e.employee_id AND ngay_lam < e.start_date) THEN
            RAISE EXCEPTION 'Ngày vào làm mới làm vô hiệu phân công đã tồn tại';
        END IF;
        IF EXISTS (SELECT FROM don_hang WHERE ma_nv_lap = e.employee_id
                   AND (thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date < e.start_date) THEN
            RAISE EXCEPTION 'Ngày vào làm mới làm vô hiệu đơn hàng đã lập';
        END IF;
        IF EXISTS (SELECT FROM phieu_nhap WHERE ma_nv_nhan = e.employee_id
                   AND (thoi_diem_nhap AT TIME ZONE 'Asia/Ho_Chi_Minh')::date < e.start_date) THEN
            RAISE EXCEPTION 'Ngày vào làm mới làm vô hiệu phiếu nhập đã nhận';
        END IF;
    END IF;
    IF EXISTS (SELECT FROM chi_nhanh WHERE ma_nv_phu_trach = e.employee_id
               AND (ma_cn <> e.branch_id OR e.status <> 'DANG_LAM')) THEN
        RAISE EXCEPTION 'Cần thay người phụ trách trước khi chuyển chi nhánh hoặc cho nghỉ';
    END IF;
    IF EXISTS (
        WITH RECURSIVE ancestors(id) AS (
            SELECT e.manager_id
            UNION
            SELECT nv.ma_nv_cap_tren FROM nhan_vien nv JOIN ancestors a ON nv.ma_nv = a.id
        )
        SELECT FROM ancestors WHERE id = e.employee_id
    ) THEN RAISE EXCEPTION 'Chu trình quản lý'; END IF;
    INSERT INTO nhan_vien (ma_nv, ho_ten, sdt_nv, email_nv, ngay_vao_lam, trang_thai_nv,
                           chuc_vu, luong_ca_nhan, ma_cn, ma_nv_cap_tren)
    VALUES (e.employee_id, e.name, e.phone, e.email, e.start_date, e.status,
            e.role, e.salary, e.branch_id, e.manager_id)
    ON CONFLICT (ma_nv) DO UPDATE SET
        ho_ten = excluded.ho_ten, sdt_nv = excluded.sdt_nv, email_nv = excluded.email_nv,
        ngay_vao_lam = excluded.ngay_vao_lam, trang_thai_nv = excluded.trang_thai_nv,
        chuc_vu = excluded.chuc_vu, luong_ca_nhan = excluded.luong_ca_nhan,
        ma_cn = excluded.ma_cn, ma_nv_cap_tren = excluded.ma_nv_cap_tren;
    RETURN e;
END;
$$;

CREATE OR REPLACE FUNCTION fn_hr_save_branch(data jsonb) RETURNS vw_hr_branch
LANGUAGE plpgsql AS $$
DECLARE
    b vw_hr_branch;
    manager vw_hr_employee;
    creating boolean;
    old_opened_on date;
BEGIN
    PERFORM fn_hr_validate_object(data, ARRAY['branch_id','name','address','phone','opened_on',
        'status','manager'], '{}', ARRAY['manager']);
    LOCK TABLE nhan_vien, chi_nhanh IN SHARE ROW EXCLUSIVE MODE;
    SELECT * INTO b FROM vw_hr_branch WHERE branch_id = data->>'branch_id';
    creating := NOT FOUND;
    old_opened_on := b.opened_on;
    BEGIN
        b := jsonb_populate_record(b, data - 'manager');
    EXCEPTION WHEN string_data_right_truncation THEN
        RAISE EXCEPTION 'Thông tin chi nhánh vượt giới hạn độ dài';
    END;
    IF NOT creating AND b.opened_on IS DISTINCT FROM old_opened_on THEN
        IF EXISTS (SELECT FROM phan_cong WHERE ma_cn = b.branch_id AND ngay_lam < b.opened_on) THEN
            RAISE EXCEPTION 'Ngày khai trương mới làm vô hiệu phân công tại chi nhánh';
        END IF;
        IF EXISTS (SELECT FROM don_hang WHERE ma_cn = b.branch_id
                   AND (thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date < b.opened_on) THEN
            RAISE EXCEPTION 'Ngày khai trương mới làm vô hiệu đơn hàng tại chi nhánh';
        END IF;
        IF EXISTS (SELECT FROM phieu_nhap WHERE ma_cn = b.branch_id
                   AND (thoi_diem_nhap AT TIME ZONE 'Asia/Ho_Chi_Minh')::date < b.opened_on) THEN
            RAISE EXCEPTION 'Ngày khai trương mới làm vô hiệu phiếu nhập tại chi nhánh';
        END IF;
    END IF;
    IF creating OR data ? 'manager' THEN
        IF creating THEN
            IF EXISTS (SELECT FROM nhan_vien WHERE ma_nv = data->'manager'->>'employee_id') THEN
                RAISE EXCEPTION 'Nhân viên phụ trách khởi tạo phải có mã mới';
            END IF;
            manager := fn_hr_save_employee(data->'manager');
        ELSE
            PERFORM fn_hr_validate_object(data->'manager', ARRAY['employee_id']);
            SELECT * INTO manager FROM vw_hr_employee
            WHERE employee_id = data->'manager'->>'employee_id';
        END IF;
        IF manager.employee_id IS NULL OR manager.branch_id IS DISTINCT FROM b.branch_id
           OR manager.status <> 'DANG_LAM' THEN
            RAISE EXCEPTION 'Người phụ trách phải đang làm tại chi nhánh';
        END IF;
        b.manager_id := manager.employee_id;
    END IF;
    INSERT INTO chi_nhanh (ma_cn, ten_cn, dia_chi_cn, sdt_cn, ngay_khai_truong, trang_thai_cn, ma_nv_phu_trach)
    VALUES (b.branch_id, b.name, b.address, b.phone, b.opened_on, b.status, b.manager_id)
    ON CONFLICT (ma_cn) DO UPDATE SET
        ten_cn = excluded.ten_cn, dia_chi_cn = excluded.dia_chi_cn, sdt_cn = excluded.sdt_cn,
        ngay_khai_truong = excluded.ngay_khai_truong, trang_thai_cn = excluded.trang_thai_cn,
        ma_nv_phu_trach = excluded.ma_nv_phu_trach;
    RETURN b;
END;
$$;

CREATE OR REPLACE FUNCTION fn_hr_save_assignment(data jsonb) RETURNS vw_hr_assignment
LANGUAGE plpgsql AS $$
DECLARE
    a vw_hr_assignment;
    v_start_date date;
    v_opened_on date;
BEGIN
    PERFORM fn_hr_validate_object(data, ARRAY['employee_id','assignment_no','work_date',
        'start_time','end_time','task','branch_id'], ARRAY['assignment_no']);
    -- Khóa cùng thứ tự với fn_hr_save_employee và fn_hr_save_branch để tuần tự hóa thay đổi mốc ngày HR.
    LOCK TABLE nhan_vien, chi_nhanh IN SHARE ROW EXCLUSIVE MODE;
    SELECT ngay_vao_lam INTO v_start_date
    FROM nhan_vien WHERE ma_nv = data->>'employee_id' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy nhân viên'; END IF;
    IF data ? 'assignment_no' THEN
        SELECT * INTO a FROM vw_hr_assignment
        WHERE employee_id = data->>'employee_id' AND assignment_no = (data->>'assignment_no')::integer;
        IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy phân công cần sửa'; END IF;
    ELSE
        SELECT coalesce(max(so_pc), 0) + 1 INTO a.assignment_no
        FROM phan_cong WHERE ma_nv = data->>'employee_id';
    END IF;
    BEGIN
        a := jsonb_populate_record(a, data);
    EXCEPTION WHEN string_data_right_truncation THEN
        RAISE EXCEPTION 'Thông tin phân công vượt giới hạn độ dài';
    END;
    SELECT ngay_khai_truong INTO v_opened_on
    FROM chi_nhanh WHERE ma_cn = a.branch_id;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy chi nhánh'; END IF;
    IF a.work_date < v_start_date THEN
        RAISE EXCEPTION 'Ngày làm việc không được trước ngày vào làm';
    END IF;
    IF a.work_date < v_opened_on THEN
        RAISE EXCEPTION 'Ngày làm việc không được trước ngày khai trương chi nhánh';
    END IF;
    IF EXISTS (SELECT FROM phan_cong WHERE ma_nv = a.employee_id AND ngay_lam = a.work_date
               AND so_pc <> a.assignment_no AND gio_bat_dau < a.end_time AND a.start_time < gio_ket_thuc)
    THEN RAISE EXCEPTION 'Nhân viên có ca chồng giờ'; END IF;
    INSERT INTO phan_cong (ma_nv, so_pc, ngay_lam, gio_bat_dau, gio_ket_thuc, nhiem_vu, ma_cn)
    VALUES (a.employee_id, a.assignment_no, a.work_date, a.start_time, a.end_time, a.task, a.branch_id)
    ON CONFLICT (ma_nv, so_pc) DO UPDATE SET ngay_lam = excluded.ngay_lam,
        gio_bat_dau = excluded.gio_bat_dau, gio_ket_thuc = excluded.gio_ket_thuc,
        nhiem_vu = excluded.nhiem_vu, ma_cn = excluded.ma_cn;
    RETURN a;
END;
$$;

CREATE OR REPLACE FUNCTION fn_check_employee_permission(employee_id text, permission text, branch_id text, occurred_at timestamptz)
RETURNS TABLE (allowed boolean, reason_code text)
LANGUAGE sql STABLE AS $$
    WITH local_time AS (SELECT occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS t),
    decision AS (
        SELECT CASE
            WHEN nv.ma_nv IS NULL THEN 'EMPLOYEE_NOT_FOUND'
            WHEN nv.trang_thai_nv <> 'DANG_LAM' THEN 'EMPLOYEE_INACTIVE'
            WHEN cn.ma_cn IS NULL THEN 'BRANCH_NOT_FOUND'
            WHEN cn.trang_thai_cn <> 'HOAT_DONG' THEN 'BRANCH_INACTIVE'
            WHEN local_time.t::date < nv.ngay_vao_lam THEN 'EMPLOYEE_NOT_STARTED'
            WHEN local_time.t::date < cn.ngay_khai_truong THEN 'BRANCH_NOT_OPENED'
            WHEN NOT EXISTS (SELECT FROM nhan_vien_quyen
                             WHERE ma_nv = employee_id AND quyen_thao_tac = permission)
                THEN 'PERMISSION_DENIED'
            WHEN NOT EXISTS (SELECT FROM phan_cong
                             WHERE ma_nv = employee_id AND ma_cn = branch_id
                               AND ngay_lam = local_time.t::date
                               AND gio_bat_dau <= local_time.t::time
                               AND local_time.t::time < gio_ket_thuc)
                THEN 'NO_ACTIVE_ASSIGNMENT'
        END AS reason
        FROM local_time
        LEFT JOIN nhan_vien nv ON nv.ma_nv = employee_id
        LEFT JOIN chi_nhanh cn ON cn.ma_cn = branch_id
    )
    SELECT reason IS NULL, reason FROM decision;
$$;

-- F04: từ chối khoảng ngày đảo ngược trong 3 function thống kê/tồn kho.
CREATE OR REPLACE FUNCTION fn_hr_top_products(p_branch text, p_from date, p_to date)
RETURNS TABLE(product_id varchar, product_name varchar, quantity_sold bigint, merchandise_amount numeric, rank bigint)
LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF p_from IS NOT NULL
       AND p_to IS NOT NULL
       AND p_from > p_to THEN
        RAISE EXCEPTION 'Ngày bắt đầu không được sau ngày kết thúc';
    END IF;
    RETURN QUERY
    SELECT sp.ma_sp, sp.ten_mon, sum(d.so_luong), sum(d.so_luong * d.don_gia_chot),
           dense_rank() OVER (ORDER BY sum(d.so_luong) DESC)
    FROM vw_hr_paid_orders o
    JOIN dong_don d ON d.ma_don = o.order_id
    JOIN san_pham sp ON sp.ma_sp = d.ma_sp
    WHERE (p_branch IS NULL OR o.branch_id = p_branch)
      AND (p_from IS NULL OR o.paid_on >= p_from)
      AND (p_to IS NULL OR o.paid_on <= p_to)
    GROUP BY sp.ma_sp, sp.ten_mon;
END;
$$;

CREATE OR REPLACE FUNCTION fn_hr_revenue(p_branch text, p_from date, p_to date, p_group_by text)
RETURNS TABLE(period date, branch_id varchar, sales_channel varchar, revenue numeric)
LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF p_from IS NOT NULL
       AND p_to IS NOT NULL
       AND p_from > p_to THEN
        RAISE EXCEPTION 'Ngày bắt đầu không được sau ngày kết thúc';
    END IF;
    IF p_group_by IS NULL OR p_group_by NOT IN ('day', 'branch', 'sales_channel') THEN
        RAISE EXCEPTION 'group_by phải là day, branch hoặc sales_channel';
    END IF;
    RETURN QUERY
    SELECT CASE WHEN p_group_by = 'day' THEN o.paid_on END,
           CASE WHEN p_group_by = 'branch' THEN o.branch_id END,
           CASE WHEN p_group_by = 'sales_channel' THEN o.sales_channel END,
           sum(t.amount_due)
    FROM vw_hr_paid_orders o
    CROSS JOIN LATERAL fn_calculate_order_totals(o.order_id) t
    WHERE (p_branch IS NULL OR o.branch_id = p_branch)
      AND o.paid_on BETWEEN p_from AND p_to
    GROUP BY 1, 2, 3;
END;
$$;

CREATE OR REPLACE FUNCTION fn_calculate_inventory(p_branch text, date_from date, date_to date)
RETURNS TABLE(branch_id text, ingredient_id text, received numeric, consumed numeric, remaining numeric, unit text)
LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF date_from IS NOT NULL
       AND date_to IS NOT NULL
       AND date_from > date_to THEN
        RAISE EXCEPTION 'Ngày bắt đầu không được sau ngày kết thúc';
    END IF;
    RETURN QUERY
    WITH movements AS (
        SELECT p.ma_cn, d.ma_nl, (p.thoi_diem_nhap AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS day,
               d.so_luong_nhap AS incoming, 0::numeric AS outgoing
        FROM phieu_nhap p JOIN chi_tiet_nhap d USING (so_phieu)
        WHERE p_branch IS NULL OR p.ma_cn = p_branch
        UNION ALL
        SELECT o.ma_cn, c.ma_nl, (o.thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,
               0, d.so_luong * c.dinh_luong
        FROM don_hang o JOIN dong_don d USING (ma_don) JOIN cong_thuc c USING (ma_sp)
        WHERE o.trang_thai_don = 'HOAN_TAT' AND (p_branch IS NULL OR o.ma_cn = p_branch)
        UNION ALL
        SELECT t.ma_cn, t.ma_nl, NULL::date, 0, 0 FROM ton t WHERE p_branch IS NULL OR t.ma_cn = p_branch
    )
    SELECT m.ma_cn::text, m.ma_nl::text,
           coalesce(sum(m.incoming) FILTER (WHERE date_from IS NULL OR m.day >= date_from), 0),
           coalesce(sum(m.outgoing) FILTER (WHERE date_from IS NULL OR m.day >= date_from), 0),
           sum(m.incoming - m.outgoing), n.don_vi_tinh::text
    FROM movements m JOIN nguyen_lieu n USING (ma_nl)
    WHERE date_to IS NULL OR m.day <= date_to OR m.day IS NULL
    GROUP BY m.ma_cn, m.ma_nl, n.don_vi_tinh;
END;
$$;
