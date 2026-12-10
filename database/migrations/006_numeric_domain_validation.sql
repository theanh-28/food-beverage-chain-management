-- DB-02: kiểm tra miền numeric trên giá trị đầu vào trước khi ép về scale của cột.
-- Hai definition dưới đây thay thế đúng function từ migration 004; module SQL vẫn là snapshot lịch sử.

CREATE OR REPLACE FUNCTION fn_hr_save_employee(data jsonb) RETURNS vw_hr_employee
LANGUAGE plpgsql AS $$
DECLARE e vw_hr_employee;
BEGIN
    PERFORM fn_hr_validate_object(data, ARRAY['employee_id','name','phone','email','start_date',
        'status','role','salary','branch_id','manager_id'], ARRAY['salary']);
    -- Kiểm tra JSON gốc trước khi numeric(14,2) làm tròn giá trị âm rất nhỏ thành 0.
    IF data ? 'salary' AND (data->>'salary')::numeric < 0 THEN
        RAISE EXCEPTION 'Giá trị lương âm';
    END IF;
    -- Tuần tự hóa các thay đổi cây quản lý, kể cả thay đổi ở hai nhánh khác nhau.
    LOCK TABLE nhan_vien, chi_nhanh IN SHARE ROW EXCLUSIVE MODE;
    SELECT * INTO e FROM vw_hr_employee WHERE employee_id = data->>'employee_id';
    BEGIN
        e := jsonb_populate_record(e, data);
    EXCEPTION WHEN string_data_right_truncation OR numeric_value_out_of_range THEN
        RAISE EXCEPTION 'Thông tin nhân viên vượt giới hạn độ dài hoặc miền số';
    END;
    IF EXISTS (SELECT FROM chi_nhanh WHERE ma_nv_phu_trach = e.employee_id
               AND (ma_cn <> e.branch_id OR e.status <> 'DANG_LAM')) THEN
        RAISE EXCEPTION 'Cần thay người phụ trách trước khi chuyển chi nhánh hoặc cho nghỉ';
    END IF;
    IF EXISTS (
        WITH RECURSIVE ancestors(id) AS (
            SELECT e.manager_id
            -- UNION loại mã cấp trên đã gặp để dừng cả khi dữ liệu cũ có vòng.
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

CREATE OR REPLACE FUNCTION fn_sales_update_order(
    p_order_id text,p_sales_channel text,p_discount_type text,p_discount_value numeric,p_customer jsonb
) RETURNS TABLE(order_id text,sales_channel text,discount_type text,discount_value numeric,actual_discount numeric,amount_due numeric)
LANGUAGE plpgsql AS $$
DECLARE d don_hang%ROWTYPE; c jsonb := p_customer;
       totals record;
BEGIN
    SELECT * INTO d FROM don_hang WHERE ma_don=p_order_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy đơn hàng'; END IF;
    IF d.trang_thai_tt='DA_THANH_TOAN' OR d.trang_thai_don IN ('HOAN_TAT','HUY') THEN
        RAISE EXCEPTION 'Không thể sửa đơn đã thanh toán, hoàn tất hoặc hủy';
    END IF;
    IF p_sales_channel IS NOT NULL AND d.trang_thai_don <> 'NHAP' THEN
        RAISE EXCEPTION 'Chỉ đổi kênh bán khi đơn ở trạng thái NHAP';
    END IF;
    IF p_sales_channel IS NOT NULL AND p_sales_channel NOT IN ('TAI_CHO','MANG_DI','GIAO_HANG') THEN
        RAISE EXCEPTION 'Kênh bán không hợp lệ';
    END IF;
    IF p_discount_type IS NOT NULL AND p_discount_type NOT IN ('KHONG_GIAM','PHAN_TRAM','SO_TIEN') THEN
        RAISE EXCEPTION 'Loại giảm giá không hợp lệ';
    END IF;
    IF p_discount_value IS NOT NULL AND p_discount_value < 0 THEN RAISE EXCEPTION 'Giá trị giảm âm'; END IF;
    IF p_discount_value > 999999999999.99 THEN
        RAISE EXCEPTION 'Giá trị giảm vượt giới hạn numeric(14,2)';
    END IF;
    -- Kiểm tra giá trị hiệu lực trước khi cột numeric(14,2) làm tròn vượt ngưỡng về 100 hoặc 0.
    IF COALESCE(p_discount_type, d.loai_giam) = 'PHAN_TRAM' AND
       (CASE WHEN p_discount_value IS NOT NULL THEN p_discount_value
             WHEN p_discount_type = 'KHONG_GIAM' THEN 0
             ELSE d.gia_tri_giam END) > 100 THEN
        RAISE EXCEPTION 'Phần trăm giảm không được vượt 100';
    END IF;
    IF COALESCE(p_discount_type, d.loai_giam) = 'KHONG_GIAM' AND
       (CASE WHEN p_discount_value IS NOT NULL THEN p_discount_value
             WHEN p_discount_type = 'KHONG_GIAM' THEN 0
             ELSE d.gia_tri_giam END) <> 0 THEN
        RAISE EXCEPTION 'KHONG_GIAM phải có giá trị 0';
    END IF;
    IF c IS NOT NULL THEN
        PERFORM fn_sales_validate_customer(c);
    END IF;
    UPDATE don_hang SET
        kenh_ban=COALESCE(p_sales_channel,kenh_ban),
        loai_giam=COALESCE(p_discount_type,loai_giam),
        gia_tri_giam=CASE
            WHEN p_discount_value IS NOT NULL THEN p_discount_value
            WHEN p_discount_type='KHONG_GIAM' THEN 0
            ELSE gia_tri_giam
        END,
        ten_khach=CASE WHEN c IS NULL THEN ten_khach ELSE c->>'name' END,
        sdt_khach=CASE WHEN c IS NULL THEN sdt_khach ELSE c->>'phone' END,
        dia_chi_nhan=CASE WHEN c IS NULL THEN dia_chi_nhan ELSE c->>'delivery_address' END
    WHERE ma_don=p_order_id;
    SELECT * INTO d FROM don_hang WHERE ma_don=p_order_id;
    IF d.kenh_ban='GIAO_HANG' AND
       (NULLIF(regexp_replace(d.ten_khach, '[[:space:]]', '', 'g'), '') IS NULL
        OR NULLIF(regexp_replace(d.sdt_khach, '[[:space:]]', '', 'g'), '') IS NULL
        OR NULLIF(regexp_replace(d.dia_chi_nhan, '[[:space:]]', '', 'g'), '') IS NULL) THEN
        RAISE EXCEPTION 'Đơn giao hàng cần đủ thông tin khách hàng';
    END IF;
    IF d.loai_giam='KHONG_GIAM' AND d.gia_tri_giam<>0 THEN RAISE EXCEPTION 'KHONG_GIAM phải có giá trị 0'; END IF;
    IF d.loai_giam='PHAN_TRAM' AND d.gia_tri_giam>100 THEN RAISE EXCEPTION 'Phần trăm giảm không được vượt 100'; END IF;
    SELECT * INTO totals FROM fn_calculate_order_totals(p_order_id);
    RETURN QUERY SELECT p_order_id,d.kenh_ban::text,d.loai_giam::text,d.gia_tri_giam,totals.actual_discount,totals.amount_due;
END;
$$;
