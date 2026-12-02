-- M2 business-object installation. The migration runner owns the transaction.
-- Production execution requires an approved backup and a maintenance window with no business writes.

-- Prevent sales/recipe data from changing after the historical-data preflight.
LOCK TABLE dong_don, cong_thuc IN SHARE MODE;

DO $preflight$
DECLARE
    collision record;
    missing_count bigint;
    missing_products text[];
BEGIN
    FOR collision IN
        WITH expected(kind, name) AS (
            SELECT 'FUNCTION', unnest(ARRAY[
                'fn_check_employee_permission', 'fn_hr_validate_object',
                'fn_hr_save_employee', 'fn_hr_save_branch', 'fn_hr_save_assignment',
                'fn_hr_save_permissions', 'fn_hr_top_products', 'fn_hr_revenue',
                'fn_inventory_check_amount', 'fn_inventory_validate',
                'fn_inventory_save_product', 'fn_inventory_save_ingredient',
                'fn_inventory_save_supplier', 'fn_inventory_lines',
                'fn_inventory_save_recipe', 'fn_inventory_require_recipe',
                'fn_inventory_create_receipt', 'fn_calculate_inventory',
                'fn_inventory_set_threshold', 'fn_calculate_order_totals',
                'fn_sales_require_permission', 'fn_sales_validate_customer',
                'fn_sales_create_draft', 'fn_sales_add_line', 'fn_sales_update_line',
                'fn_sales_delete_line', 'fn_sales_update_order',
                'fn_sales_confirm_order', 'fn_sales_pay_order', 'fn_sales_change_status'
            ]::text[])
            UNION ALL
            SELECT 'VIEW', unnest(ARRAY[
                'vw_hr_employee', 'vw_hr_branch', 'vw_hr_assignment', 'vw_hr_paid_orders',
                'vw_inventory_product', 'vw_inventory_ingredient', 'vw_inventory_supplier',
                'vw_inventory_receipt', 'vw_inventory_receipt_lines', 'vw_inventory_stock'
            ]::text[])
            UNION ALL SELECT 'TRIGGER', 'trg_inventory_require_recipe'
            UNION ALL SELECT 'SEQUENCE', unnest(ARRAY[
                'seq_inventory_receipt', 'seq_sales_order_id'
            ]::text[])
        ),
        existing AS (
            SELECT 'FUNCTION'::text AS kind, p.proname AS name
            FROM pg_proc p
            JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = current_schema()
            UNION ALL
            SELECT CASE c.relkind WHEN 'v' THEN 'VIEW' ELSE 'SEQUENCE' END, c.relname
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = current_schema() AND c.relkind IN ('v', 'S')
            UNION ALL
            SELECT 'TRIGGER', t.tgname
            FROM pg_trigger t
            JOIN pg_class c ON c.oid = t.tgrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = current_schema() AND NOT t.tgisinternal
        )
        SELECT e.kind, e.name
        FROM expected e JOIN existing x USING (kind, name)
        ORDER BY e.kind, e.name
    LOOP
        RAISE EXCEPTION 'Business object collision: % % in schema %',
            collision.kind, collision.name, current_schema();
    END LOOP;

    SELECT count(*),
           ARRAY(
               SELECT DISTINCT d.ma_sp
               FROM dong_don d
               WHERE NOT EXISTS (SELECT 1 FROM cong_thuc c WHERE c.ma_sp = d.ma_sp)
               ORDER BY d.ma_sp
               LIMIT 10
           )
    INTO missing_count, missing_products
    FROM dong_don d
    WHERE NOT EXISTS (SELECT 1 FROM cong_thuc c WHERE c.ma_sp = d.ma_sp);

    IF missing_count > 0 THEN
        RAISE EXCEPTION
            'Historical sales lines without recipe: % row(s); product sample: %',
            missing_count, array_to_string(missing_products, ', ');
    END IF;
END
$preflight$;

-- BEGIN M1 HR_ANALYTICS DDL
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

-- B02: Sales gửi SELL khi kiểm tra quyền bán. So khớp mã quyền chính xác.
-- Xét lần lượt nhân viên, chi nhánh, quyền và ca. allowed=true đi cùng reason_code=NULL.
-- Đổi thời điểm sang giờ Việt Nam và dùng khoảng [bắt đầu, kết thúc) để hai ca liền nhau không chồng.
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
DECLARE field record; raw_value text;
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
        raw_value := field.value #>> '{}';
        -- PostgreSQL cũng nhận ngày tương đối và giờ 24:00, ngoài định dạng nghiệp vụ.
        IF field.key IN ('start_date', 'opened_on', 'work_date')
           AND (raw_value !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' OR NOT pg_input_is_valid(raw_value, 'date')) THEN
            RAISE EXCEPTION 'Ngày không hợp lệ: %', field.key;
        ELSIF field.key IN ('start_time', 'end_time')
           AND raw_value !~ '^([01][0-9]|2[0-3]):[0-5][0-9](:[0-5][0-9])?$' THEN
            RAISE EXCEPTION 'Giờ không hợp lệ: %', field.key;
        ELSIF field.key = 'assignment_no' AND NOT pg_input_is_valid(raw_value, 'integer') THEN
            RAISE EXCEPTION 'Số phân công không hợp lệ';
        END IF;
    END LOOP;
END;
$$;

-- hr.save_employee (R2/R3, B03): nhận hồ sơ JSON và trả nhân viên đã lưu.
-- jsonb_populate_record giữ trường bị bỏ qua. NULL tường minh xóa giá trị nếu cột cho phép.
CREATE FUNCTION fn_hr_save_employee(data jsonb) RETURNS vw_hr_employee
LANGUAGE plpgsql AS $$
DECLARE e vw_hr_employee;
BEGIN
    PERFORM fn_hr_validate_object(data, ARRAY['employee_id','name','phone','email','start_date',
        'status','role','salary','branch_id','manager_id'], ARRAY['salary']);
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

-- hr.save_branch (R1, B02): nhận chi nhánh và người phụ trách, trả chi nhánh đã lưu.
-- FK deferred cho phép tạo người phụ trách trước chi nhánh mới trong cùng giao dịch.
CREATE FUNCTION fn_hr_save_branch(data jsonb) RETURNS vw_hr_branch
LANGUAGE plpgsql AS $$
DECLARE b vw_hr_branch; manager vw_hr_employee; creating boolean;
BEGIN
    PERFORM fn_hr_validate_object(data, ARRAY['branch_id','name','address','phone','opened_on',
        'status','manager'], '{}', ARRAY['manager']);
    LOCK TABLE nhan_vien, chi_nhanh IN SHARE ROW EXCLUSIVE MODE;
    SELECT * INTO b FROM vw_hr_branch WHERE branch_id = data->>'branch_id';
    creating := NOT FOUND;
    BEGIN
        b := jsonb_populate_record(b, data - 'manager');
    EXCEPTION WHEN string_data_right_truncation THEN
        RAISE EXCEPTION 'Thông tin chi nhánh vượt giới hạn độ dài';
    END;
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

-- hr.save_assignment (R4, B04): nhận ca JSON, trả ca đã lưu cùng số phân công.
-- Khi sửa, trường bị bỏ qua giữ giá trị cũ. NULL tường minh tuân theo ràng buộc cột.
CREATE FUNCTION fn_hr_save_assignment(data jsonb) RETURNS vw_hr_assignment
LANGUAGE plpgsql AS $$
DECLARE a vw_hr_assignment;
BEGIN
    PERFORM fn_hr_validate_object(data, ARRAY['employee_id','assignment_no','work_date',
        'start_time','end_time','task','branch_id'], ARRAY['assignment_no']);
    -- Khóa nhân viên trước khi cấp số và kiểm tra ca trên mọi chi nhánh.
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
    BEGIN
        a := jsonb_populate_record(a, data);
    EXCEPTION WHEN string_data_right_truncation THEN
        RAISE EXCEPTION 'Thông tin phân công vượt giới hạn độ dài';
    END;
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

-- hr.save_permissions (R2, B02): nhận mã nhân viên và mảng quyền, trả số quyền lưu.
-- Thay toàn bộ quyền trong cùng giao dịch. Mảng rỗng thu hồi cả tập quyền.
CREATE FUNCTION fn_hr_save_permissions(p_employee text, items jsonb)
RETURNS TABLE(employee_id text, permission_count bigint) LANGUAGE plpgsql AS $$
BEGIN
    PERFORM FROM nhan_vien WHERE ma_nv = p_employee FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy nhân viên'; END IF;
    IF jsonb_typeof(items) IS DISTINCT FROM 'array' THEN RAISE EXCEPTION 'Cần mảng quyền'; END IF;
    PERFORM fn_hr_validate_object(value, ARRAY['permission']) FROM jsonb_array_elements(items);
    IF EXISTS (SELECT FROM jsonb_array_elements(items)
               WHERE coalesce(value->>'permission', '') = ''
                  OR (value->>'permission') ~ '^[[:space:]]|[[:space:]]$'
                  OR char_length(value->>'permission') > 40)
    THEN RAISE EXCEPTION 'Mã quyền cần từ 1 đến 40 ký tự và không có khoảng trắng ở hai đầu'; END IF;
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

-- analytics.top_products (R15): lọc đơn đã thanh toán theo chi nhánh và ngày.
-- Xếp hạng theo số lượng, dùng giá chốt từng dòng để tính tiền hàng trước giảm giá.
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

-- analytics.revenue (R15): nhận chi nhánh, kỳ báo cáo và cách nhóm.
-- Doanh thu dùng số phải trả do Sales tính, theo ngày thanh toán tại Việt Nam.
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
-- END M1 HR_ANALYTICS DDL

-- BEGIN M1 INVENTORY DDL
-- Migration đề xuất cho issue #2. Leader cấp số trước khi tích hợp.
-- So khớp dữ liệu JSON với kiểu và kích thước cột trước khi ép kiểu.
-- PostgreSQL làm tròn numeric(14,s) trước khi kiểm tra phần nguyên.
CREATE FUNCTION fn_inventory_check_amount(amount numeric, decimals integer)
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    IF abs(round(amount, decimals)) >= power(10::numeric, 14 - decimals) THEN
        RAISE EXCEPTION 'Giá trị vượt giới hạn numeric(14,%)', decimals;
    END IF;
END;
$$;

CREATE FUNCTION fn_inventory_validate(data jsonb, fields text[], numbers text[] DEFAULT '{}')
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    k text; v jsonb;
    limits CONSTANT jsonb := '{"product_id":20,"ingredient_id":20,"supplier_id":20,
        "branch_id":20,"employee_id":20,"status":20,"type":20,"phone":20,
        "size":30,"unit":30,"name":160,"email":254}';
BEGIN
    IF jsonb_typeof(data) IS DISTINCT FROM 'object' THEN RAISE EXCEPTION 'Cần một object'; END IF;
    FOR k, v IN SELECT * FROM jsonb_each(data) LOOP
        IF NOT k = ANY(fields) THEN RAISE EXCEPTION 'Trường ngoài contract: %', k; END IF;
        IF jsonb_typeof(v) <> 'null' AND jsonb_typeof(v) <>
            (CASE WHEN k = ANY(numbers) THEN 'number' ELSE 'string' END)
        THEN RAISE EXCEPTION 'Sai kiểu dữ liệu: %', k; END IF;
        IF char_length(data->>k) > (limits->>k)::int THEN
            RAISE EXCEPTION 'Trường % vượt độ dài cho phép', k;
        END IF;
        IF k = ANY(numbers) THEN
            PERFORM fn_inventory_check_amount((data->>k)::numeric,
                CASE WHEN k = 'quantity' THEN 3 ELSE 2 END);
        END IF;
    END LOOP;
END;
$$;

-- Các view danh mục dùng tên trường của Registry và giữ kiểu cột của bảng gốc.
CREATE VIEW vw_inventory_product AS
SELECT ma_sp AS product_id,
       ten_mon AS name,
       kich_co AS size,
       loai_sp AS type,
       mo_ta_sp AS description,
       trang_thai_sp AS status,
       gia_ban AS price
FROM san_pham;

-- Ba hàm lưu danh mục gộp JSON với hàng cũ: trường vắng giữ nguyên, JSON null xóa giá trị nếu cột cho phép.
CREATE FUNCTION fn_inventory_save_product(data jsonb) RETURNS vw_inventory_product
LANGUAGE plpgsql AS $$
DECLARE old_row vw_inventory_product; item vw_inventory_product;
BEGIN
    PERFORM fn_inventory_validate(data, ARRAY['product_id', 'name', 'size', 'type', 'description', 'status', 'price'], ARRAY['price']);
    -- Cả trường hợp tạo mới cùng mã cũng cần tuần tự hóa trước khi gộp bản cập nhật.
    PERFORM pg_advisory_xact_lock(hashtext('san_pham'), hashtext(data->>'product_id'));
    SELECT * INTO old_row FROM vw_inventory_product WHERE product_id = data->>'product_id' FOR UPDATE;
    item := jsonb_populate_record(old_row, data);
    IF old_row.product_id IS NOT NULL AND (item.name, item.size, item.type)
       IS DISTINCT FROM (old_row.name, old_row.size, old_row.type)
       AND EXISTS (SELECT FROM dong_don WHERE ma_sp = item.product_id) THEN
        RAISE EXCEPTION 'Sản phẩm đã dùng: tạo mã mới khi đổi tên, kích cỡ hoặc loại';
    END IF;
    IF (data->>'price')::numeric < 0 THEN RAISE EXCEPTION 'Giá bán âm'; END IF;
    INSERT INTO san_pham (ma_sp, ten_mon, kich_co, loai_sp, mo_ta_sp, trang_thai_sp, gia_ban)
    VALUES (item.product_id, item.name, item.size, item.type, item.description, item.status, item.price)
    ON CONFLICT (ma_sp) DO UPDATE SET
        ten_mon = excluded.ten_mon,
        kich_co = excluded.kich_co,
        loai_sp = excluded.loai_sp,
        mo_ta_sp = excluded.mo_ta_sp,
        trang_thai_sp = excluded.trang_thai_sp,
        gia_ban = excluded.gia_ban;
    RETURN item;
END;
$$;

CREATE VIEW vw_inventory_ingredient AS
SELECT ma_nl AS ingredient_id,
       ten_nl AS name,
       don_vi_tinh AS unit,
       cach_bao_quan AS storage,
       trang_thai_nl AS status
FROM nguyen_lieu;

CREATE FUNCTION fn_inventory_save_ingredient(data jsonb) RETURNS vw_inventory_ingredient
LANGUAGE plpgsql AS $$
DECLARE old_row vw_inventory_ingredient; item vw_inventory_ingredient;
BEGIN
    PERFORM fn_inventory_validate(data, ARRAY['ingredient_id', 'name', 'unit', 'storage', 'status']);
    -- Cả trường hợp tạo mới cùng mã cũng cần tuần tự hóa trước khi gộp bản cập nhật.
    PERFORM pg_advisory_xact_lock(hashtext('nguyen_lieu'), hashtext(data->>'ingredient_id'));
    SELECT * INTO old_row FROM vw_inventory_ingredient WHERE ingredient_id = data->>'ingredient_id' FOR UPDATE;
    item := jsonb_populate_record(old_row, data);
    IF item.unit IS DISTINCT FROM old_row.unit AND old_row.ingredient_id IS NOT NULL
       AND (EXISTS (SELECT FROM chi_tiet_nhap WHERE ma_nl = item.ingredient_id)
         OR EXISTS (SELECT FROM cong_thuc WHERE ma_nl = item.ingredient_id)
         OR EXISTS (SELECT FROM ton WHERE ma_nl = item.ingredient_id)) THEN
        RAISE EXCEPTION 'Đơn vị đã được dùng trong nhập hàng, công thức hoặc ngưỡng';
    END IF;
    INSERT INTO nguyen_lieu (ma_nl, ten_nl, don_vi_tinh, cach_bao_quan, trang_thai_nl)
    VALUES (item.ingredient_id, item.name, item.unit, item.storage, item.status)
    ON CONFLICT (ma_nl) DO UPDATE SET
        ten_nl = excluded.ten_nl,
        don_vi_tinh = excluded.don_vi_tinh,
        cach_bao_quan = excluded.cach_bao_quan,
        trang_thai_nl = excluded.trang_thai_nl;
    RETURN item;
END;
$$;

CREATE VIEW vw_inventory_supplier AS
SELECT ma_ncc AS supplier_id,
       ten_ncc AS name,
       sdt_ncc AS phone,
       email_ncc AS email,
       dia_chi_ncc AS address,
       trang_thai_ncc AS status
FROM nha_cung_cap;

CREATE FUNCTION fn_inventory_save_supplier(data jsonb) RETURNS vw_inventory_supplier
LANGUAGE plpgsql AS $$
DECLARE old_row vw_inventory_supplier; item vw_inventory_supplier;
BEGIN
    PERFORM fn_inventory_validate(data, ARRAY['supplier_id', 'name', 'phone', 'email', 'address', 'status']);
    -- Cả trường hợp tạo mới cùng mã cũng cần tuần tự hóa trước khi gộp bản cập nhật.
    PERFORM pg_advisory_xact_lock(hashtext('nha_cung_cap'), hashtext(data->>'supplier_id'));
    SELECT * INTO old_row FROM vw_inventory_supplier WHERE supplier_id = data->>'supplier_id' FOR UPDATE;
    item := jsonb_populate_record(old_row, data);
    INSERT INTO nha_cung_cap (ma_ncc, ten_ncc, sdt_ncc, email_ncc, dia_chi_ncc, trang_thai_ncc)
    VALUES (item.supplier_id, item.name, item.phone, item.email, item.address, item.status)
    ON CONFLICT (ma_ncc) DO UPDATE SET
        ten_ncc = excluded.ten_ncc,
        sdt_ncc = excluded.sdt_ncc,
        email_ncc = excluded.email_ncc,
        dia_chi_ncc = excluded.dia_chi_ncc,
        trang_thai_ncc = excluded.trang_thai_ncc;
    RETURN item;
END;
$$;

CREATE FUNCTION fn_inventory_lines(items jsonb, for_receipt boolean)
RETURNS TABLE(ingredient_id text, quantity numeric, unit_price numeric)
LANGUAGE plpgsql AS $$
DECLARE item jsonb; fields text[] := ARRAY['ingredient_id', 'quantity'];
BEGIN
    IF jsonb_typeof(items) IS DISTINCT FROM 'array' THEN RAISE EXCEPTION 'Cần mảng lines'; END IF;
    IF jsonb_array_length(items) = 0 THEN RAISE EXCEPTION 'Cần ít nhất một dòng'; END IF;
    IF for_receipt THEN fields := array_append(fields, 'unit_price'); END IF;
    FOR item IN SELECT value FROM jsonb_array_elements(items) LOOP
        PERFORM fn_inventory_validate(item, fields, ARRAY['quantity','unit_price']);
        ingredient_id := item->>'ingredient_id';
        quantity := (item->>'quantity')::numeric;
        unit_price := (item->>'unit_price')::numeric;
        IF ingredient_id IS NULL OR quantity IS NULL OR quantity <= 0
           OR (for_receipt AND (unit_price IS NULL OR unit_price < 0)) THEN
            RAISE EXCEPTION 'Dòng nguyên liệu thiếu hoặc sai số lượng/đơn giá';
        END IF;
        RETURN NEXT;
    END LOOP;
END;
$$;

-- Khóa FOR UPDATE xung đột với FOR KEY SHARE của Sales. Kiểm tra lại lịch sử sau khi có khóa.
-- Thay toàn bộ công thức trong cùng giao dịch để Sales luôn thấy một công thức hoàn chỉnh.
CREATE FUNCTION fn_inventory_save_recipe(p_product text, items jsonb)
RETURNS TABLE(product_id text, line_count integer, updated boolean) LANGUAGE plpgsql AS $$
BEGIN
    PERFORM FROM san_pham WHERE ma_sp = p_product FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy sản phẩm'; END IF;
    IF EXISTS (SELECT FROM dong_don WHERE ma_sp = p_product) THEN
        RAISE EXCEPTION 'Sản phẩm đã có dòng đơn, cần tạo mã mới để thay công thức';
    END IF;
    DELETE FROM cong_thuc WHERE ma_sp = p_product;
    INSERT INTO cong_thuc(ma_sp, ma_nl, dinh_luong)
    SELECT p_product, ingredient_id, quantity FROM fn_inventory_lines(items, false);
    GET DIAGNOSTICS line_count = ROW_COUNT;
    RETURN QUERY SELECT p_product, line_count, true;
END;
$$;

-- Đồng bộ lần đầu Sales dùng sản phẩm với thay đổi công thức/định danh của Inventory.
CREATE FUNCTION fn_inventory_require_recipe() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM FROM san_pham WHERE ma_sp = NEW.ma_sp FOR KEY SHARE;
    IF NOT EXISTS (SELECT FROM cong_thuc WHERE ma_sp = NEW.ma_sp) THEN
        RAISE EXCEPTION 'Sản phẩm chưa có công thức: %', NEW.ma_sp;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_inventory_require_recipe BEFORE INSERT OR UPDATE OF ma_sp ON dong_don
FOR EACH ROW EXECUTE FUNCTION fn_inventory_require_recipe();

CREATE VIEW vw_inventory_receipt AS
SELECT so_phieu AS receipt_id, thoi_diem_nhap AS received_at, ma_ncc AS supplier_id,
       ma_cn AS branch_id, ma_nv_nhan AS employee_id, ghi_chu_nhap AS note
FROM phieu_nhap;

-- Gom các dòng theo phiếu; giữ số lượng và đơn giá tại lần nhập.
CREATE VIEW vw_inventory_receipt_lines AS
SELECT d.so_phieu AS receipt_id, count(*)::int AS line_count,
       jsonb_agg(jsonb_build_object(
          'ingredient_id', d.ma_nl, 'ingredient_name', n.ten_nl, 'unit', n.don_vi_tinh,
          'quantity', d.so_luong_nhap, 'unit_price', d.don_gia_nhap
       ) ORDER BY d.ma_nl) AS lines
FROM chi_tiet_nhap d JOIN nguyen_lieu n USING (ma_nl)
GROUP BY d.so_phieu;

-- Số phiếu cấp riêng cho mỗi lần thử; rollback hoàn tác header và lines nhưng không thu hồi số sequence.
CREATE SEQUENCE seq_inventory_receipt MAXVALUE 999999999999999999;
CREATE FUNCTION fn_inventory_create_receipt(data jsonb, items jsonb)
RETURNS TABLE(receipt_id text, received_at timestamptz, line_count integer, lines jsonb)
LANGUAGE plpgsql SET timezone = 'Asia/Ho_Chi_Minh' AS $$
DECLARE
    permit record; new_id text; moment timestamptz;
    catalog_status text; material_id text;
BEGIN
    PERFORM fn_inventory_validate(data, ARRAY['supplier_id','branch_id','employee_id','received_at','note']);
    IF (data->>'received_at') IS NULL OR (data->>'received_at') !~
       '^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}(:[0-9]{2}([.][0-9]+)?)?(Z|[+-][0-9]{2}(:?[0-9]{2})?)?$' THEN
        RAISE EXCEPTION 'Thời điểm nhập cần ngày và giờ dạng ISO';
    END IF;
    BEGIN
        moment := (data->>'received_at')::timestamptz;
    EXCEPTION WHEN invalid_datetime_format OR datetime_field_overflow OR invalid_time_zone_displacement_value THEN
        RAISE EXCEPTION 'Thời điểm nhập không hợp lệ';
    END;
    SELECT * INTO STRICT permit FROM fn_check_employee_permission(
        data->>'employee_id', 'NHAP_HANG', data->>'branch_id', moment);
    IF permit.allowed IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'Từ chối nhập hàng: %', permit.reason_code;
    END IF;
    -- FOR SHARE giữ trạng thái đã kiểm đến khi phiếu commit, kể cả khi danh mục đang được sửa.
    SELECT trang_thai_ncc INTO catalog_status FROM nha_cung_cap
    WHERE ma_ncc = data->>'supplier_id' FOR SHARE;
    IF NOT FOUND THEN
        RAISE foreign_key_violation USING MESSAGE = 'Không tìm thấy nhà cung cấp';
    ELSIF catalog_status <> 'HOP_TAC' THEN
        RAISE EXCEPTION 'Nhà cung cấp đã ngừng hợp tác';
    END IF;
    -- Khóa theo thứ tự mã thống nhất khi nhiều phiếu có nguyên liệu chung.
    FOR material_id IN SELECT DISTINCT l.ingredient_id FROM fn_inventory_lines(items, true) l
                       ORDER BY l.ingredient_id LOOP
        SELECT trang_thai_nl INTO catalog_status FROM nguyen_lieu
        WHERE ma_nl = material_id FOR SHARE;
        IF NOT FOUND THEN
            RAISE foreign_key_violation USING MESSAGE = 'Không tìm thấy nguyên liệu';
        ELSIF catalog_status <> 'DANG_DUNG' THEN
            RAISE EXCEPTION 'Nguyên liệu đã ngừng dùng: %', material_id;
        END IF;
    END LOOP;
    -- Bỏ qua cả những mã đã tồn tại trước khi cài sequence.
    LOOP
        new_id := 'PN' || nextval('seq_inventory_receipt');
        INSERT INTO phieu_nhap(so_phieu, thoi_diem_nhap, ma_ncc, ma_cn, ma_nv_nhan, ghi_chu_nhap)
        VALUES(new_id, moment, data->>'supplier_id', data->>'branch_id', data->>'employee_id', data->>'note')
        ON CONFLICT (so_phieu) DO NOTHING;
        EXIT WHEN FOUND;
    END LOOP;
    INSERT INTO chi_tiet_nhap(so_phieu, ma_nl, so_luong_nhap, don_gia_nhap)
    SELECT new_id, l.ingredient_id, l.quantity, l.unit_price FROM fn_inventory_lines(items, true) l;
    RETURN QUERY SELECT new_id, moment, v.line_count, v.lines
                 FROM vw_inventory_receipt_lines v WHERE v.receipt_id = new_id;
END;
$$;

CREATE FUNCTION fn_calculate_inventory(p_branch text, date_from date, date_to date)
RETURNS TABLE(branch_id text, ingredient_id text, received numeric, consumed numeric, remaining numeric, unit text)
LANGUAGE sql STABLE AS $$
    -- Ba nguồn phát sinh: nhập kho, tiêu hao từng dòng bán (gồm topping) và cặp đã đặt ngưỡng dù chưa phát sinh.
    WITH movements AS (
        SELECT p.ma_cn, d.ma_nl, (p.thoi_diem_nhap AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS day,
               d.so_luong_nhap AS incoming, 0::numeric AS outgoing
        FROM phieu_nhap p JOIN chi_tiet_nhap d USING (so_phieu)
        WHERE p_branch IS NULL OR p.ma_cn = p_branch
        UNION ALL
        -- Phân kỳ theo ngày tạo tại Việt Nam. Khi đơn chuyển sang HOAN_TAT, báo cáo kỳ tạo đơn sẽ tính lại tiêu hao.
        SELECT o.ma_cn, c.ma_nl, (o.thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,
               0, d.so_luong * c.dinh_luong
        FROM don_hang o JOIN dong_don d USING (ma_don) JOIN cong_thuc c USING (ma_sp)
        WHERE o.trang_thai_don = 'HOAN_TAT' AND (p_branch IS NULL OR o.ma_cn = p_branch)
        UNION ALL
        SELECT ma_cn, ma_nl, NULL::date, 0, 0 FROM ton WHERE p_branch IS NULL OR ma_cn = p_branch
    )
    -- date_to giới hạn toàn bộ phát sinh; date_from chỉ giới hạn nhập/tiêu hao để tồn cuối kỳ còn số dư đầu kỳ.
    SELECT m.ma_cn::text, m.ma_nl::text,
           coalesce(sum(incoming) FILTER (WHERE date_from IS NULL OR day >= date_from), 0),
           coalesce(sum(outgoing) FILTER (WHERE date_from IS NULL OR day >= date_from), 0),
           sum(incoming - outgoing), n.don_vi_tinh::text
    FROM movements m JOIN nguyen_lieu n USING (ma_nl)
    WHERE date_to IS NULL OR day <= date_to OR day IS NULL
    GROUP BY m.ma_cn, m.ma_nl, n.don_vi_tinh;
$$;

-- Hiện kho dùng ngưỡng 0 nếu chưa cấu hình; quy ước dùng chung với HR đã được duyệt (D2-02).
CREATE VIEW vw_inventory_stock AS
SELECT i.branch_id, i.ingredient_id, i.unit, i.received AS quantity_received,
       i.consumed AS quantity_consumed, i.remaining AS quantity_remaining,
       coalesce(t.nguong_toi_thieu, 0) AS minimum_threshold,
       i.remaining < coalesce(t.nguong_toi_thieu, 0) AS below_threshold
FROM fn_calculate_inventory(NULL, NULL, NULL) i
LEFT JOIN ton t ON t.ma_cn = i.branch_id AND t.ma_nl = i.ingredient_id;

CREATE FUNCTION fn_inventory_set_threshold(p_branch text, p_ingredient text, p_minimum numeric)
RETURNS TABLE(branch_id text, ingredient_id text, minimum_threshold numeric) LANGUAGE plpgsql AS $$
BEGIN
    PERFORM fn_inventory_check_amount(p_minimum, 3);
    IF char_length(p_branch) > 20 OR char_length(p_ingredient) > 20 THEN
        RAISE EXCEPTION 'Mã chi nhánh hoặc nguyên liệu quá dài';
    END IF;
    IF p_minimum < 0 THEN RAISE EXCEPTION 'Ngưỡng tồn phải không âm'; END IF;
    RETURN QUERY
        INSERT INTO ton(ma_cn, ma_nl, nguong_toi_thieu) VALUES (p_branch, p_ingredient, p_minimum)
        ON CONFLICT (ma_cn, ma_nl) DO UPDATE SET nguong_toi_thieu = excluded.nguong_toi_thieu
        RETURNING ma_cn::text, ma_nl::text, nguong_toi_thieu;
END;
$$;
-- END M1 INVENTORY DDL

-- BEGIN M1 SALES DDL
-- DDL đề xuất cho issue #3. Leader cấp số migration và review trước khi tích hợp.
-- Các function dưới đây được gọi bởi file operation runtime; không chạy DDL trong request.

CREATE SEQUENCE seq_sales_order_id;

-- B08/B10/B11: nguồn tính tiền duy nhất cho đơn hàng; được Sales và Analytics dùng chung.
-- Input: mã đơn. Output: tiền hàng, giảm thực tế, phải trả và hai trạng thái; không ghi dữ liệu.
CREATE FUNCTION fn_calculate_order_totals(p_order_id text)
RETURNS TABLE (
    merchandise_amount numeric,
    actual_discount numeric,
    amount_due numeric,
    payment_status text,
    order_status text
)
LANGUAGE sql STABLE AS $$
    WITH order_data AS (
        SELECT d.loai_giam, d.gia_tri_giam, d.trang_thai_tt, d.trang_thai_don
        FROM don_hang d WHERE d.ma_don = p_order_id
    ),
    subtotal AS (
        SELECT COALESCE(sum(x.so_luong::numeric * x.don_gia_chot), 0) AS amount
        FROM dong_don x WHERE x.ma_don = p_order_id
    ),
    calculated AS (
        SELECT s.amount,
               CASE o.loai_giam
                   WHEN 'PHAN_TRAM' THEN round(s.amount * o.gia_tri_giam / 100, 2)
                   WHEN 'SO_TIEN' THEN least(s.amount, o.gia_tri_giam)
                   ELSE 0::numeric
               END AS discount,
               o.trang_thai_tt, o.trang_thai_don
        FROM order_data o CROSS JOIN subtotal s
    )
    SELECT amount, discount,
           greatest(amount - discount, 0),
           trang_thai_tt, trang_thai_don
    FROM calculated;
$$;

-- B02: ủy quyền kiểm tra quyền/ca cho HR; Sales không tự suy diễn quyền nhân viên.
-- Input: nhân viên, quyền, chi nhánh, thời điểm. HR cung cấp allowed/reason_code.
CREATE FUNCTION fn_sales_require_permission(
    p_employee_id text, p_permission text, p_branch_id text, p_at timestamptz
) RETURNS void LANGUAGE plpgsql AS $$
DECLARE result record;
BEGIN
    SELECT * INTO result
    FROM fn_check_employee_permission(p_employee_id, p_permission, p_branch_id, p_at);
    IF NOT COALESCE(result.allowed, false) THEN
        -- P0001 (RaiseException) là lỗi nghiệp vụ và được API ánh xạ thành HTTP 400.
        RAISE EXCEPTION 'Không đủ quyền hoặc phân công: %', COALESCE(result.reason_code, 'UNKNOWN');
    END IF;
END;
$$;

-- Rà soát JSON customer trước khi ghi: chỉ nhận string/null theo contract và giới hạn cột.
-- B09: xác thực customer JSON dùng chung cho tạo/cập nhật đơn; không áp đặt định dạng SĐT ngoài contract.
-- Giới hạn name/phone khớp cột don_hang; address là TEXT nên không tự đặt giới hạn.
CREATE FUNCTION fn_sales_validate_customer(p_customer jsonb)
RETURNS void LANGUAGE plpgsql AS $customer$
DECLARE field_name text; field_value jsonb;
BEGIN
    IF jsonb_typeof(p_customer) IS DISTINCT FROM 'object' THEN
        RAISE EXCEPTION 'Thông tin khách hàng phải là object';
    END IF;
    IF EXISTS (
        SELECT 1 FROM jsonb_object_keys(p_customer) AS keys(key)
        WHERE key NOT IN ('name','phone','delivery_address')
    ) THEN
        RAISE EXCEPTION 'Thông tin khách hàng có trường ngoài contract';
    END IF;
    FOR field_name, field_value IN SELECT key, value FROM jsonb_each(p_customer) LOOP
        IF jsonb_typeof(field_value) NOT IN ('string','null') THEN
            RAISE EXCEPTION 'Trường khách hàng % phải là string hoặc null', field_name;
        END IF;
    END LOOP;
    IF jsonb_typeof(p_customer->'name')='string'
       AND char_length(p_customer->>'name') > 120 THEN
        RAISE EXCEPTION 'Tên khách hàng vượt 120 ký tự';
    END IF;
    IF jsonb_typeof(p_customer->'phone')='string'
       AND char_length(p_customer->>'phone') > 20 THEN
        RAISE EXCEPTION 'Số điện thoại khách hàng vượt 20 ký tự';
    END IF;
END;
$customer$;

-- R6/B02/B09: tạo đơn NHAP, xác thực quyền SELL và thông tin giao hàng.
-- Advisory lock theo chi nhánh-ngày bảo vệ số phục vụ; sequence cấp mã đơn không trùng.
-- Timestamp và quyền được xác định sau khi lấy lock để không dùng nhầm ngày/ca nếu phải chờ qua nửa đêm.
CREATE FUNCTION fn_sales_create_draft(
    p_branch_id text, p_employee_id text, p_sales_channel text, p_customer jsonb
) RETURNS TABLE(order_id text, service_no integer, order_status text, created_at timestamptz)
LANGUAGE plpgsql AS $create_draft$
DECLARE v_now timestamptz;
       v_local_date date;
       v_service integer;
       v_id text;
       v_customer jsonb := COALESCE(p_customer, '{}'::jsonb);
BEGIN
    IF p_sales_channel NOT IN ('TAI_CHO','MANG_DI','GIAO_HANG') THEN
        RAISE EXCEPTION 'Kênh bán không hợp lệ';
    END IF;
    PERFORM fn_sales_validate_customer(v_customer);
    IF p_sales_channel = 'GIAO_HANG' AND
       (NULLIF(regexp_replace(v_customer->>'name', '[[:space:]]', '', 'g'), '') IS NULL
        OR NULLIF(regexp_replace(v_customer->>'phone', '[[:space:]]', '', 'g'), '') IS NULL
        OR NULLIF(regexp_replace(v_customer->>'delivery_address', '[[:space:]]', '', 'g'), '') IS NULL) THEN
        RAISE EXCEPTION 'Đơn giao hàng cần tên, số điện thoại và địa chỉ';
    END IF;
    LOOP
        v_now := clock_timestamp();
        v_local_date := (v_now AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;
        PERFORM pg_advisory_xact_lock(hashtext(p_branch_id), v_local_date - DATE '2000-01-01');
        v_now := clock_timestamp();
        EXIT WHEN (v_now AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = v_local_date;
    END LOOP;
    PERFORM fn_sales_require_permission(p_employee_id, 'SELL', p_branch_id, v_now);
    SELECT COALESCE(max(d.so_phuc_vu),0)+1 INTO v_service
    FROM don_hang d
    WHERE d.ma_cn=p_branch_id
      AND (d.thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date=v_local_date;
    v_id := 'D' || lpad(nextval('seq_sales_order_id')::text, 19, '0');
    INSERT INTO don_hang(ma_don,thoi_diem_tao,so_phuc_vu,kenh_ban,trang_thai_don,
                         ten_khach,sdt_khach,dia_chi_nhan,ma_cn,ma_nv_lap)
    VALUES(v_id,v_now,v_service,p_sales_channel,'NHAP',
           v_customer->>'name',v_customer->>'phone',v_customer->>'delivery_address',
           p_branch_id,p_employee_id);
    RETURN QUERY SELECT v_id,v_service,'NHAP'::text,v_now;
END;
$create_draft$;

-- R7/B06/B11: thêm món/topping trong đơn NHAP chưa thanh toán.
-- Khóa đơn trước, sau đó FOR SHARE sản phẩm/cha để tuần tự hóa với Inventory FOR UPDATE.
-- Giá hiện tại được lưu vào don_gia_chot; topping chỉ được gắn trực tiếp vào đồ uống cùng đơn.
CREATE FUNCTION fn_sales_add_line(
    p_order_id text,p_product_id text,p_quantity integer,p_parent_line integer,p_note text
) RETURNS TABLE(order_id text,line_no integer,product_id text,quantity integer,parent_line integer,order_status text)
LANGUAGE plpgsql AS $$
DECLARE d don_hang%ROWTYPE; p san_pham%ROWTYPE; parent_product san_pham%ROWTYPE;
       v_line integer;
BEGIN
    SELECT * INTO d FROM don_hang WHERE ma_don=p_order_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy đơn hàng'; END IF;
    IF d.trang_thai_don <> 'NHAP' OR d.trang_thai_tt <> 'CHUA_THANH_TOAN' THEN
        RAISE EXCEPTION 'Chỉ thêm dòng khi đơn ở trạng thái NHAP và chưa thanh toán';
    END IF;
    -- Khóa sản phẩm đến hết transaction để Inventory không thể đổi loại/ngừng bán
    -- giữa lúc Sales kiểm tra invariant B06 và lúc INSERT dòng đơn.
    SELECT * INTO p FROM san_pham
    WHERE ma_sp=p_product_id AND trang_thai_sp='DANG_BAN'
    FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Sản phẩm không tồn tại hoặc ngừng bán'; END IF;
    IF p_quantity IS NULL OR p_quantity <= 0 THEN RAISE EXCEPTION 'Số lượng phải dương'; END IF;
    IF p.loai_sp='DO_UONG' AND (p_quantity <> 1 OR p_parent_line IS NOT NULL) THEN
        RAISE EXCEPTION 'Mỗi dòng đồ uống chỉ có số lượng 1 và không có dòng cha';
    ELSIF p.loai_sp='DO_AN_VAT' AND p_parent_line IS NOT NULL THEN
        RAISE EXCEPTION 'Món ăn vặt không được là topping';
    ELSIF p.loai_sp='TOPPING' THEN
        IF p_parent_line IS NULL THEN RAISE EXCEPTION 'Topping phải thuộc một đồ uống'; END IF;
        SELECT sp.* INTO parent_product FROM dong_don dd
        JOIN san_pham sp ON sp.ma_sp=dd.ma_sp
        WHERE dd.ma_don=p_order_id AND dd.so_dong=p_parent_line
        FOR SHARE OF sp;
        IF NOT FOUND OR parent_product.loai_sp <> 'DO_UONG' THEN
            RAISE EXCEPTION 'Topping phải thuộc dòng đồ uống trong cùng đơn';
        END IF;
    ELSIF p_parent_line IS NOT NULL THEN
        RAISE EXCEPTION 'Chỉ topping mới có dòng cha';
    END IF;
    SELECT COALESCE(max(so_dong),0)+1 INTO v_line FROM dong_don WHERE ma_don=p_order_id;
    INSERT INTO dong_don(ma_don,so_dong,ma_sp,so_luong,don_gia_chot,ghi_chu_mon,so_dong_cha)
    VALUES(p_order_id,v_line,p_product_id,p_quantity,p.gia_ban,p_note,p_parent_line);
    RETURN QUERY SELECT p_order_id,v_line,p_product_id,p_quantity,p_parent_line,d.trang_thai_don::text;
END;
$$;

-- R7/B06/B11: sửa số lượng/ghi chú khi đơn còn NHAP; khóa đơn rồi khóa dòng.
-- Không đổi sản phẩm hoặc giá chốt; đồ uống luôn có số lượng đúng 1.
CREATE FUNCTION fn_sales_update_line(
    p_order_id text,p_line_no integer,p_quantity integer,p_note text
) RETURNS TABLE(order_id text,line_no integer,product_id text,quantity integer,parent_line integer,order_status text)
LANGUAGE plpgsql AS $$
DECLARE d don_hang%ROWTYPE; l dong_don%ROWTYPE; p san_pham%ROWTYPE;
BEGIN
    SELECT * INTO d FROM don_hang WHERE ma_don=p_order_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy đơn hàng'; END IF;
    IF d.trang_thai_don <> 'NHAP' OR d.trang_thai_tt <> 'CHUA_THANH_TOAN' THEN
        RAISE EXCEPTION 'Không thể sửa dòng ở trạng thái hiện tại';
    END IF;
    SELECT * INTO l FROM dong_don WHERE ma_don=p_order_id AND so_dong=p_line_no FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy dòng đơn'; END IF;
    SELECT * INTO p FROM san_pham WHERE ma_sp=l.ma_sp;
    IF p_quantity IS NOT NULL AND p_quantity <= 0 THEN RAISE EXCEPTION 'Số lượng phải dương'; END IF;
    IF p_quantity IS NOT NULL AND p.loai_sp='DO_UONG' AND p_quantity <> 1 THEN
        RAISE EXCEPTION 'Mỗi dòng đồ uống có số lượng 1';
    END IF;
    UPDATE dong_don SET so_luong=COALESCE(p_quantity,so_luong),
                        ghi_chu_mon=COALESCE(p_note,ghi_chu_mon)
    WHERE ma_don=p_order_id AND so_dong=p_line_no;
    RETURN QUERY SELECT x.ma_don::text,x.so_dong,x.ma_sp::text,x.so_luong,x.so_dong_cha,d.trang_thai_don::text
    FROM dong_don x WHERE x.ma_don=p_order_id AND x.so_dong=p_line_no;
END;
$$;

-- R7/B06/B11: chỉ xóa dòng trong đơn NHAP chưa thanh toán; khóa đơn trước khi kiểm tra.
-- Không xóa đồ uống khi còn topping con; người dùng phải xóa topping trước.
CREATE FUNCTION fn_sales_delete_line(p_order_id text,p_line_no integer)
RETURNS TABLE(order_id text,line_no integer,deleted boolean)
LANGUAGE plpgsql AS $$
DECLARE d don_hang%ROWTYPE;
BEGIN
    SELECT * INTO d FROM don_hang WHERE ma_don=p_order_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy đơn hàng'; END IF;
    IF d.trang_thai_don <> 'NHAP' OR d.trang_thai_tt <> 'CHUA_THANH_TOAN' THEN
        RAISE EXCEPTION 'Không thể xóa dòng ở trạng thái hiện tại';
    END IF;
    IF NOT EXISTS(SELECT 1 FROM dong_don WHERE ma_don=p_order_id AND so_dong=p_line_no) THEN
        RAISE EXCEPTION 'Không tìm thấy dòng đơn';
    END IF;
    IF EXISTS(SELECT 1 FROM dong_don WHERE ma_don=p_order_id AND so_dong_cha=p_line_no) THEN
        RAISE EXCEPTION 'Phải xóa topping trước khi xóa đồ uống';
    END IF;
    DELETE FROM dong_don WHERE ma_don=p_order_id AND so_dong=p_line_no;
    RETURN QUERY SELECT p_order_id,p_line_no,true;
END;
$$;

-- R6/R8/R10/B08-B11: cập nhật kênh, customer và giảm giá; khóa đơn trước khi đọc trạng thái.
-- Giảm giá được cap ở tiền hàng trong fn_calculate_order_totals; không sửa đơn đã trả/hoàn tất/hủy.
CREATE FUNCTION fn_sales_update_order(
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

-- R7/R9/R10/B02/B06-B11: xác nhận đơn NHAP có món chính và chưa thanh toán.
-- Chốt giá danh mục vào dong_don tại thời điểm xác nhận; HR kiểm quyền SELL trong cùng transaction.
CREATE FUNCTION fn_sales_confirm_order(p_order_id text,p_employee_id text)
RETURNS TABLE(order_id text,order_status text,confirmed_at timestamptz,merchandise_amount numeric,actual_discount numeric,amount_due numeric)
LANGUAGE plpgsql AS $$
DECLARE d don_hang%ROWTYPE; v_now timestamptz; totals record;
BEGIN
    SELECT * INTO d FROM don_hang WHERE ma_don=p_order_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy đơn hàng'; END IF;
    v_now := clock_timestamp();
    PERFORM fn_sales_require_permission(p_employee_id,'SELL',d.ma_cn,v_now);
    IF d.trang_thai_don <> 'NHAP' OR d.trang_thai_tt <> 'CHUA_THANH_TOAN' THEN
        RAISE EXCEPTION 'Chỉ xác nhận đơn NHAP chưa thanh toán';
    END IF;
    IF NOT EXISTS(SELECT 1 FROM dong_don dd JOIN san_pham sp ON sp.ma_sp=dd.ma_sp
                  WHERE dd.ma_don=p_order_id AND sp.loai_sp IN ('DO_UONG','DO_AN_VAT')) THEN
        RAISE EXCEPTION 'Đơn phải có ít nhất một món chính';
    END IF;
    UPDATE dong_don dd SET don_gia_chot=sp.gia_ban
    FROM san_pham sp WHERE dd.ma_sp=sp.ma_sp AND dd.ma_don=p_order_id;
    UPDATE don_hang SET trang_thai_don='DA_XAC_NHAN' WHERE ma_don=p_order_id;
    SELECT * INTO totals FROM fn_calculate_order_totals(p_order_id);
    RETURN QUERY SELECT p_order_id,'DA_XAC_NHAN'::text,v_now,totals.merchandise_amount,totals.actual_discount,totals.amount_due;
END;
$$;

-- R9-R10/B10-B11: thanh toán đúng một lần cho đơn DA_XAC_NHAN.
-- FOR UPDATE trên don_hang tuần tự hóa thanh toán cạnh tranh; amount_due lấy từ hàm tính chung.
CREATE FUNCTION fn_sales_pay_order(p_order_id text,p_payment_method text,p_reference text)
RETURNS TABLE(order_id text,payment_status text,paid_at timestamptz,amount_due numeric)
LANGUAGE plpgsql AS $$
DECLARE d don_hang%ROWTYPE; v_now timestamptz; totals record;
BEGIN
    SELECT * INTO d FROM don_hang WHERE ma_don=p_order_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy đơn hàng'; END IF;
    v_now := clock_timestamp();
    IF d.trang_thai_don <> 'DA_XAC_NHAN' OR d.trang_thai_tt <> 'CHUA_THANH_TOAN' THEN
        RAISE EXCEPTION 'Đơn phải ở DA_XAC_NHAN và chưa thanh toán';
    END IF;
    IF p_payment_method IS NULL OR p_payment_method NOT IN ('TIEN_MAT','CHUYEN_KHOAN') THEN
        RAISE EXCEPTION 'Phương thức thanh toán không hợp lệ';
    END IF;
    IF p_reference IS NOT NULL AND
       (length(p_reference)>100
        OR NULLIF(regexp_replace(p_reference, '[[:space:]]', '', 'g'), '') IS NULL) THEN
        RAISE EXCEPTION 'Mã tham chiếu phải có nội dung và không quá 100 ký tự';
    END IF;
    IF p_payment_method='CHUYEN_KHOAN' AND p_reference IS NULL THEN
        RAISE EXCEPTION 'Chuyển khoản bắt buộc có mã tham chiếu';
    END IF;
    SELECT * INTO totals FROM fn_calculate_order_totals(p_order_id);
    UPDATE don_hang SET phuong_thuc_tt=p_payment_method,ma_tham_chieu=p_reference,
        thoi_diem_tt=v_now,trang_thai_tt='DA_THANH_TOAN'
    WHERE ma_don=p_order_id;
    RETURN QUERY SELECT p_order_id,'DA_THANH_TOAN'::text,v_now,totals.amount_due;
END;
$$;

-- R9/B10-B11: chuyển DANG_CHE_BIEN/HOAN_TAT/HUY theo state machine.
-- Chế biến và hoàn tất yêu cầu đã thanh toán; đơn đã thanh toán không được hủy khi chưa có refund.
CREATE FUNCTION fn_sales_change_status(p_order_id text,p_status text,p_employee_id text)
RETURNS TABLE(order_id text,order_status text,payment_status text)
LANGUAGE plpgsql AS $$
DECLARE d don_hang%ROWTYPE; v_now timestamptz;
BEGIN
    SELECT * INTO d FROM don_hang WHERE ma_don=p_order_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy đơn hàng'; END IF;
    v_now := clock_timestamp();
    PERFORM fn_sales_require_permission(p_employee_id,'SELL',d.ma_cn,v_now);
    IF p_status NOT IN ('DANG_CHE_BIEN','HOAN_TAT','HUY') THEN
        RAISE EXCEPTION 'Trạng thái đích không hợp lệ';
    END IF;
    IF p_status='DANG_CHE_BIEN' AND
       (d.trang_thai_don<>'DA_XAC_NHAN' OR d.trang_thai_tt<>'DA_THANH_TOAN') THEN
        RAISE EXCEPTION 'Chỉ chuyển đơn đã xác nhận và thanh toán sang chế biến';
    ELSIF p_status='HOAN_TAT' AND (d.trang_thai_don<>'DANG_CHE_BIEN' OR d.trang_thai_tt<>'DA_THANH_TOAN') THEN
        RAISE EXCEPTION 'Chỉ hoàn tất đơn đang chế biến và đã thanh toán';
    ELSIF p_status='HUY' AND
       (d.trang_thai_tt<>'CHUA_THANH_TOAN' OR d.trang_thai_don NOT IN ('NHAP','DA_XAC_NHAN')) THEN
        RAISE EXCEPTION 'Chỉ hủy đơn NHAP hoặc DA_XAC_NHAN chưa thanh toán';
    END IF;
    UPDATE don_hang SET trang_thai_don=p_status WHERE ma_don=p_order_id;
    RETURN QUERY SELECT p_order_id,p_status,d.trang_thai_tt::text;
END;
$$;
-- END M1 SALES DDL

-- Initialize each new sequence after all reviewed objects exist.
DO $sequences$
DECLARE
    sales_max numeric;
    inventory_max numeric;
    sales_next numeric;
    inventory_next numeric;
BEGIN
    SELECT max(substring(ma_don FROM 2)::numeric)
    INTO sales_max
    FROM don_hang
    WHERE ma_don ~ '^D[0-9]{19}$';

    IF sales_max IS NULL THEN
        sales_next := 1;
    ELSIF sales_max >= 9223372036854775807::numeric THEN
        RAISE EXCEPTION 'No valid value remains for seq_sales_order_id (max historical suffix: %)',
            sales_max;
    ELSE
        sales_next := sales_max + 1;
    END IF;

    SELECT max(substring(so_phieu FROM 3)::numeric)
    INTO inventory_max
    FROM phieu_nhap
    WHERE so_phieu ~ '^PN[1-9][0-9]*$';

    IF inventory_max IS NULL THEN
        inventory_next := 1;
    ELSIF inventory_max >= 999999999999999999::numeric THEN
        RAISE EXCEPTION
            'No valid value remains for seq_inventory_receipt (max historical suffix: %)',
            inventory_max;
    ELSE
        inventory_next := inventory_max + 1;
    END IF;

    EXECUTE format('ALTER SEQUENCE seq_sales_order_id RESTART WITH %s', sales_next);
    EXECUTE format('ALTER SEQUENCE seq_inventory_receipt RESTART WITH %s', inventory_next);
END
$sequences$;

-- Verify the complete object inventory and execute the three shared contracts without writes.
DO $smoke$
DECLARE
    missing text[];
BEGIN
    WITH expected(kind, name) AS (
        SELECT 'FUNCTION', unnest(ARRAY[
            'fn_check_employee_permission', 'fn_hr_validate_object',
            'fn_hr_save_employee', 'fn_hr_save_branch', 'fn_hr_save_assignment',
            'fn_hr_save_permissions', 'fn_hr_top_products', 'fn_hr_revenue',
            'fn_inventory_check_amount', 'fn_inventory_validate',
            'fn_inventory_save_product', 'fn_inventory_save_ingredient',
            'fn_inventory_save_supplier', 'fn_inventory_lines',
            'fn_inventory_save_recipe', 'fn_inventory_require_recipe',
            'fn_inventory_create_receipt', 'fn_calculate_inventory',
            'fn_inventory_set_threshold', 'fn_calculate_order_totals',
            'fn_sales_require_permission', 'fn_sales_validate_customer',
            'fn_sales_create_draft', 'fn_sales_add_line', 'fn_sales_update_line',
            'fn_sales_delete_line', 'fn_sales_update_order',
            'fn_sales_confirm_order', 'fn_sales_pay_order', 'fn_sales_change_status'
        ]::text[])
        UNION ALL
        SELECT 'VIEW', unnest(ARRAY[
            'vw_hr_employee', 'vw_hr_branch', 'vw_hr_assignment', 'vw_hr_paid_orders',
            'vw_inventory_product', 'vw_inventory_ingredient', 'vw_inventory_supplier',
            'vw_inventory_receipt', 'vw_inventory_receipt_lines', 'vw_inventory_stock'
        ]::text[])
        UNION ALL SELECT 'TRIGGER', 'trg_inventory_require_recipe'
        UNION ALL SELECT 'SEQUENCE', unnest(ARRAY[
            'seq_inventory_receipt', 'seq_sales_order_id'
        ]::text[])
    ),
    actual AS (
        SELECT 'FUNCTION'::text AS kind, p.proname AS name
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = current_schema()
        UNION ALL
        SELECT CASE c.relkind WHEN 'v' THEN 'VIEW' ELSE 'SEQUENCE' END, c.relname
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = current_schema() AND c.relkind IN ('v', 'S')
        UNION ALL
        SELECT 'TRIGGER', t.tgname
        FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = current_schema() AND NOT t.tgisinternal
    )
    SELECT array_agg(e.kind || ' ' || e.name ORDER BY e.kind, e.name)
    INTO missing
    FROM expected e
    LEFT JOIN actual a USING (kind, name)
    WHERE a.name IS NULL;

    IF missing IS NOT NULL THEN
        RAISE EXCEPTION 'Business-object smoke test missing: %', array_to_string(missing, ', ');
    END IF;

    PERFORM * FROM fn_check_employee_permission(
        '__M2_SMOKE_EMPLOYEE__', 'SELL', '__M2_SMOKE_BRANCH__', now());
    PERFORM * FROM fn_calculate_order_totals('__M2_SMOKE_ORDER__');
    PERFORM * FROM fn_calculate_inventory(NULL, NULL, NULL);
END
$smoke$;
