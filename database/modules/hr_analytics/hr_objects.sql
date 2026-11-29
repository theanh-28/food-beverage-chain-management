-- Đề xuất migration cho issue #4. Leader cấp số trước khi tích hợp.
CREATE VIEW vw_hr_employee AS
SELECT ma_nv AS employee_id, ho_ten AS name, sdt_nv AS phone, email_nv AS email,
       ngay_vao_lam AS start_date, trang_thai_nv AS status, chuc_vu AS role,
       luong_ca_nhan AS salary, ma_cn AS branch_id, ma_nv_cap_tren AS manager_id
FROM nhan_vien;

CREATE VIEW vw_hr_branch AS
SELECT ma_cn AS branch_id, ten_cn AS name, dia_chi_cn AS address, sdt_cn AS phone,
       ngay_khai_truong AS opened_on, trang_thai_cn AS status, ma_nv_phu_trach AS manager_id
FROM chi_nhanh;

CREATE VIEW vw_hr_assignment AS
SELECT ma_nv AS employee_id, so_pc AS assignment_no, ngay_lam AS work_date,
       gio_bat_dau AS start_time, gio_ket_thuc AS end_time, nhiem_vu AS task, ma_cn AS branch_id
FROM phan_cong;

CREATE FUNCTION fn_check_employee_permission(employee_id text, permission text, branch_id text, occurred_at timestamptz)
RETURNS TABLE (allowed boolean, reason_code text)
LANGUAGE sql STABLE AS $$
    WITH local_time AS (SELECT occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS t),
    decision AS (
        SELECT CASE
            WHEN nv.ma_nv IS NULL THEN 'EMPLOYEE_NOT_FOUND'
            WHEN nv.trang_thai_nv <> 'DANG_LAM' THEN 'EMPLOYEE_INACTIVE'
            WHEN cn.ma_cn IS NULL THEN 'BRANCH_NOT_FOUND'
            WHEN cn.trang_thai_cn <> 'HOAT_DONG' THEN 'BRANCH_INACTIVE'
            WHEN NOT EXISTS (SELECT FROM nhan_vien_quyen
                             WHERE ma_nv = employee_id AND quyen_thao_tac = permission)
                THEN 'PERMISSION_DENIED'
            WHEN NOT EXISTS (SELECT FROM phan_cong
                             WHERE ma_nv = employee_id AND ma_cn = branch_id
                               AND ngay_lam = t::date AND gio_bat_dau <= t::time AND t::time < gio_ket_thuc)
                THEN 'NO_ACTIVE_ASSIGNMENT'
        END AS reason
        FROM local_time
        LEFT JOIN nhan_vien nv ON nv.ma_nv = employee_id
        LEFT JOIN chi_nhanh cn ON cn.ma_cn = branch_id
    )
    SELECT reason IS NULL, reason FROM decision;
$$;

-- Loại sai kiểu và khóa lạ trước khi ánh xạ JSON sang kiểu cột.
CREATE FUNCTION fn_hr_validate_object(data jsonb, fields text[], numeric_fields text[] DEFAULT '{}',
                                      object_fields text[] DEFAULT '{}')
RETURNS void LANGUAGE plpgsql AS $$
DECLARE field record;
BEGIN
    IF jsonb_typeof(data) IS DISTINCT FROM 'object' THEN
        RAISE EXCEPTION 'Cần một object JSON';
    END IF;
    FOR field IN SELECT * FROM jsonb_each(data) LOOP
        IF NOT field.key = ANY(fields) THEN
            RAISE EXCEPTION 'Trường ngoài contract: %', field.key;
        ELSIF jsonb_typeof(field.value) <> 'null' AND jsonb_typeof(field.value) <>
              (CASE WHEN field.key = ANY(numeric_fields) THEN 'number'
                   WHEN field.key = ANY(object_fields) THEN 'object' ELSE 'string' END) THEN
            RAISE EXCEPTION 'Sai kiểu trường %', field.key;
        END IF;
    END LOOP;
END;
$$;

CREATE FUNCTION fn_hr_save_employee(data jsonb) RETURNS vw_hr_employee
LANGUAGE plpgsql AS $$
DECLARE e vw_hr_employee;
BEGIN
    PERFORM fn_hr_validate_object(data, ARRAY['employee_id','name','phone','email','start_date',
        'status','role','salary','branch_id','manager_id'], ARRAY['salary']);
    -- Tuần tự hóa các thay đổi cây quản lý, kể cả thay đổi ở hai nhánh khác nhau.
    LOCK TABLE nhan_vien, chi_nhanh IN SHARE ROW EXCLUSIVE MODE;
    SELECT * INTO e FROM vw_hr_employee WHERE employee_id = data->>'employee_id';
    e := jsonb_populate_record(e, data);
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

CREATE FUNCTION fn_hr_save_branch(data jsonb) RETURNS vw_hr_branch
LANGUAGE plpgsql AS $$
DECLARE b vw_hr_branch; manager vw_hr_employee; creating boolean;
BEGIN
    PERFORM fn_hr_validate_object(data, ARRAY['branch_id','name','address','phone','opened_on',
        'status','manager'], '{}', ARRAY['manager']);
    LOCK TABLE nhan_vien, chi_nhanh IN SHARE ROW EXCLUSIVE MODE;
    SELECT * INTO b FROM vw_hr_branch WHERE branch_id = data->>'branch_id';
    creating := NOT FOUND;
    b := jsonb_populate_record(b, data - 'manager');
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

CREATE FUNCTION fn_hr_save_assignment(data jsonb) RETURNS vw_hr_assignment
LANGUAGE plpgsql AS $$
DECLARE a vw_hr_assignment;
BEGIN
    PERFORM fn_hr_validate_object(data, ARRAY['employee_id','assignment_no','work_date',
        'start_time','end_time','task','branch_id'], ARRAY['assignment_no']);
    PERFORM FROM nhan_vien WHERE ma_nv = data->>'employee_id' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy nhân viên'; END IF;
    IF data ? 'assignment_no' THEN
        SELECT * INTO a FROM vw_hr_assignment
        WHERE employee_id = data->>'employee_id' AND assignment_no = (data->>'assignment_no')::integer;
        IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy phân công cần sửa'; END IF;
    ELSE
        SELECT coalesce(max(so_pc), 0) + 1 INTO a.assignment_no
        FROM phan_cong WHERE ma_nv = data->>'employee_id';
    END IF;
    a := jsonb_populate_record(a, data);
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

CREATE FUNCTION fn_hr_save_permissions(p_employee text, items jsonb)
RETURNS TABLE(employee_id text, permission_count bigint) LANGUAGE plpgsql AS $$
BEGIN
    PERFORM FROM nhan_vien WHERE ma_nv = p_employee FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy nhân viên'; END IF;
    IF jsonb_typeof(items) IS DISTINCT FROM 'array' THEN RAISE EXCEPTION 'Cần mảng quyền'; END IF;
    PERFORM fn_hr_validate_object(value, ARRAY['permission']) FROM jsonb_array_elements(items);
    IF EXISTS (SELECT FROM jsonb_array_elements(items) WHERE nullif(trim(value->>'permission'), '') IS NULL)
    THEN RAISE EXCEPTION 'Thiếu tên quyền'; END IF;
    DELETE FROM nhan_vien_quyen WHERE ma_nv = p_employee;
    INSERT INTO nhan_vien_quyen (ma_nv, quyen_thao_tac)
    SELECT DISTINCT p_employee, value->>'permission' FROM jsonb_array_elements(items);
    GET DIAGNOSTICS permission_count = ROW_COUNT;
    employee_id := p_employee;
    RETURN NEXT;
END;
$$;

CREATE VIEW vw_hr_paid_orders AS
SELECT ma_don AS order_id, ma_cn AS branch_id, kenh_ban AS sales_channel,
       (thoi_diem_tt AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS paid_on
FROM don_hang WHERE trang_thai_tt = 'DA_THANH_TOAN';

CREATE FUNCTION fn_hr_top_products(p_branch text, p_from date, p_to date)
RETURNS TABLE(product_id varchar, product_name varchar, quantity_sold bigint, merchandise_amount numeric, rank bigint)
LANGUAGE sql STABLE AS $$
    SELECT sp.ma_sp, sp.ten_mon, sum(d.so_luong), sum(d.so_luong * d.don_gia_chot),
           dense_rank() OVER (ORDER BY sum(d.so_luong) DESC)
    FROM vw_hr_paid_orders o
    JOIN dong_don d ON d.ma_don = o.order_id
    JOIN san_pham sp ON sp.ma_sp = d.ma_sp
    WHERE (p_branch IS NULL OR o.branch_id = p_branch)
      AND (p_from IS NULL OR o.paid_on >= p_from) AND (p_to IS NULL OR o.paid_on <= p_to)
    GROUP BY sp.ma_sp, sp.ten_mon;
$$;

CREATE FUNCTION fn_hr_revenue(p_branch text, p_from date, p_to date, p_group_by text)
RETURNS TABLE(period date, branch_id varchar, sales_channel varchar, revenue numeric)
LANGUAGE plpgsql STABLE AS $$
BEGIN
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
