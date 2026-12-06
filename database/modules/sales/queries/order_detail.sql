-- Chức năng: Đọc thông tin chung của đơn, tổng tiền và danh sách dòng món.
-- Yêu cầu R6-R10: Tra cứu kênh bán, món, giảm giá, thanh toán và trạng thái.
-- Quy tắc B06/B07: Topping gắn với món hợp lệ; tiền hàng dùng giá đã chốt.
-- Đầu vào order_id là mã đơn cần xem; kết quả gồm một dòng thông tin chung,
-- customer và lines JSON (mỗi dòng có parent_line nếu là topping).
-- Truy vấn chỉ trả so_dong_cha, không JOIN dòng cha. Khóa ngoại ghép trong
-- dong_don bảo đảm dòng cha thuộc cùng đơn; function Sales kiểm loại món cha.
-- fn_calculate_order_totals tính tiền hàng, giảm thực tế và số phải trả.
SELECT
    dh.ma_don AS order_id,
    dh.ma_cn AS branch_id,
    dh.ma_nv_lap AS employee_id,
    dh.kenh_ban AS sales_channel,
    dh.trang_thai_don AS order_status,
    dh.trang_thai_tt AS payment_status,
    jsonb_build_object(
        'name', dh.ten_khach,
        'phone', dh.sdt_khach,
        'delivery_address', dh.dia_chi_nhan
    ) AS customer,
    dh.loai_giam AS discount_type,
    dh.gia_tri_giam AS discount_value,
    dh.phuong_thuc_tt AS payment_method,
    dh.ma_tham_chieu AS reference,
    dh.thoi_diem_tt AS paid_at,
    totals.merchandise_amount,
    totals.actual_discount,
    totals.amount_due,
    COALESCE(lines.items, '[]'::jsonb) AS lines
FROM don_hang AS dh
CROSS JOIN LATERAL fn_calculate_order_totals(dh.ma_don) AS totals
LEFT JOIN LATERAL (
    SELECT jsonb_agg(
        jsonb_build_object(
            'line_no', dd.so_dong,
            'product_id', dd.ma_sp,
            'product_name', sp.ten_mon,
            'quantity', dd.so_luong,
            'unit_price', dd.don_gia_chot,
            'parent_line', dd.so_dong_cha,
            'note', dd.ghi_chu_mon
        )
        ORDER BY dd.so_dong
    ) AS items
    FROM dong_don AS dd
    JOIN san_pham AS sp ON sp.ma_sp = dd.ma_sp
    WHERE dd.ma_don = dh.ma_don
) AS lines ON TRUE
WHERE dh.ma_don = %(order_id)s;
