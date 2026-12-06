-- Chức năng sales.list_orders: đọc danh sách đơn và trạng thái (R6/R10).
-- Đầu vào branch_id, date_from, date_to, status đều là bộ lọc tùy chọn;
-- NULL bỏ giới hạn tương ứng. Kết quả gồm mã, thời điểm tạo, số phục vụ,
-- chi nhánh, nhân viên, kênh và hai trạng thái; không ghi dữ liệu.
-- Ngày tạo theo giờ Việt Nam; cận trên của date_to là đầu ngày sau (nửa mở).
-- Ép kiểu ở lần tham chiếu đầu giúp Psycopg bind NULL không mơ hồ.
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
