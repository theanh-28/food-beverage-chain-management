-- DB-05: xác nhận đơn phải kiểm lại trạng thái của cả món chính và topping.
-- Đây là definition runtime mới; bản trong migration 004 và SQL module là snapshot lịch sử.
CREATE OR REPLACE FUNCTION fn_sales_confirm_order(p_order_id text,p_employee_id text)
RETURNS TABLE(order_id text,order_status text,confirmed_at timestamptz,merchandise_amount numeric,actual_discount numeric,amount_due numeric)
LANGUAGE plpgsql AS $$
DECLARE d don_hang%ROWTYPE; v_now timestamptz; totals record; product_row record;
BEGIN
    SELECT * INTO d FROM don_hang WHERE ma_don=p_order_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy đơn hàng'; END IF;
    v_now := clock_timestamp();
    PERFORM fn_sales_require_permission(p_employee_id,'SELL',d.ma_cn,v_now);
    IF d.trang_thai_don <> 'NHAP' OR d.trang_thai_tt <> 'CHUA_THANH_TOAN' THEN
        RAISE EXCEPTION 'Chỉ xác nhận đơn NHAP chưa thanh toán';
    END IF;

    -- Khóa theo mã để trạng thái và giá không đổi giữa lần kiểm tra và lúc chốt giá.
    FOR product_row IN
        SELECT sp.ma_sp, sp.trang_thai_sp
        FROM san_pham sp
        WHERE sp.ma_sp IN (SELECT dd.ma_sp FROM dong_don dd WHERE dd.ma_don=p_order_id)
        ORDER BY sp.ma_sp
        FOR SHARE OF sp
    LOOP
        IF product_row.trang_thai_sp <> 'DANG_BAN' THEN
            RAISE EXCEPTION 'Sản phẩm % đã ngừng bán; hãy xóa dòng khỏi đơn trước khi xác nhận',
                product_row.ma_sp;
        END IF;
    END LOOP;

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
