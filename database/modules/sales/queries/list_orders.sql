-- R6/R15: đọc danh sách đơn theo chi nhánh, ngày Việt Nam và trạng thái; không ghi dữ liệu.
-- Input: branch_id?, date_from?, date_to?, status?. Output: header/trạng thái đơn.
-- Bộ lọc cuối ngày dùng cận trên nửa mở để bao gồm mọi thời điểm trong ngày.
-- Filter optional được ép kiểu ngay lần tham chiếu đầu để Psycopg bind NULL không mơ hồ.
SELECT
    dh.ma_don AS order_id,
    dh.thoi_diem_tao AS created_at,
    dh.so_phuc_vu AS service_no,
    dh.ma_cn AS branch_id,
    dh.ma_nv_lap AS employee_id,
    dh.kenh_ban AS sales_channel,
    dh.trang_thai_don AS order_status,
    dh.trang_thai_tt AS payment_status
FROM don_hang AS dh
WHERE
    (%(branch_id)s::text IS NULL OR dh.ma_cn = %(branch_id)s)
    AND (%(date_from)s::date IS NULL OR dh.thoi_diem_tao >= (%(date_from)s::date::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh'))
    AND (%(date_to)s::date IS NULL OR dh.thoi_diem_tao < (((%(date_to)s::date + 1)::timestamp) AT TIME ZONE 'Asia/Ho_Chi_Minh'))
    AND (%(status)s::text IS NULL OR dh.trang_thai_don = %(status)s)
ORDER BY dh.thoi_diem_tao DESC, dh.ma_don DESC;
