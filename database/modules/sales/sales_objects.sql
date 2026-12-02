-- DDL đề xuất cho issue #3. Leader cấp số migration và review trước khi tích hợp.
-- Các function dưới đây được gọi bởi file operation runtime; không chạy DDL trong request.

CREATE SEQUENCE IF NOT EXISTS seq_sales_order_id;

-- B08/B10/B11: nguồn tính tiền duy nhất cho đơn hàng; được Sales và Analytics dùng chung.
-- Input: mã đơn. Output: tiền hàng, giảm thực tế, phải trả và hai trạng thái; không ghi dữ liệu.
CREATE OR REPLACE FUNCTION fn_calculate_order_totals(p_order_id text)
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
CREATE OR REPLACE FUNCTION fn_sales_require_permission(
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
CREATE OR REPLACE FUNCTION fn_sales_validate_customer(p_customer jsonb)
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
CREATE OR REPLACE FUNCTION fn_sales_create_draft(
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
CREATE OR REPLACE FUNCTION fn_sales_add_line(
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
CREATE OR REPLACE FUNCTION fn_sales_update_line(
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
CREATE OR REPLACE FUNCTION fn_sales_delete_line(p_order_id text,p_line_no integer)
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
CREATE OR REPLACE FUNCTION fn_sales_confirm_order(p_order_id text,p_employee_id text)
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
CREATE OR REPLACE FUNCTION fn_sales_pay_order(p_order_id text,p_payment_method text,p_reference text)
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
CREATE OR REPLACE FUNCTION fn_sales_change_status(p_order_id text,p_status text,p_employee_id text)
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
