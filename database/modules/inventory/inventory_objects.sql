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
