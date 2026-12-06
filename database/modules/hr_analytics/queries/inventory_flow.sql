-- Chức năng analytics.inventory_flow: thống kê nhập, tiêu hao và tồn (R15).
-- Quy tắc B07/B13: tiêu hao lấy từ dòng bán của đơn đã hoàn tất và công thức
-- được bảo toàn; lượng tồn được tính từ phát sinh, không lưu dư thừa.
-- branch_id, date_from, date_to là bộ lọc tùy chọn; NULL bỏ giới hạn tương ứng.
-- Kết quả gồm mã nguyên liệu, lượng nhập/tiêu hao trong kỳ, tồn cuối kỳ và đơn vị.
-- fn_calculate_inventory tính từng chi nhánh/nguyên liệu và giữ số dư trước kỳ;
-- GROUP BY cộng nhiều chi nhánh theo cùng nguyên liệu, đơn vị, không trộn g với ml.
SELECT ingredient_id, sum(received) AS received, sum(consumed) AS consumed,
       sum(remaining) AS remaining, unit
FROM fn_calculate_inventory(%(branch_id)s::text, %(date_from)s::date, %(date_to)s::date)
GROUP BY ingredient_id, unit ORDER BY ingredient_id;
