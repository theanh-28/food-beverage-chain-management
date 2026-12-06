-- Thống kê lượng nhập, tiêu hao và tồn cuối kỳ (R15).
-- Tiêu hao tính từ đơn đã hoàn tất và công thức được bảo toàn (B07, B13).
-- Tham số NULL tương ứng với việc bỏ giới hạn của bộ lọc.
SELECT ingredient_id, sum(received) AS received, sum(consumed) AS consumed,
       sum(remaining) AS remaining, unit
FROM fn_calculate_inventory(%(branch_id)s::text, %(date_from)s::date, %(date_to)s::date)
-- Tổng hợp cùng nguyên liệu và đơn vị tính, tránh cộng lẫn g với ml.
GROUP BY ingredient_id, unit ORDER BY ingredient_id;
