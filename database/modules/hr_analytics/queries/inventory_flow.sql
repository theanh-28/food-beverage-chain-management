-- analytics.inventory_flow (R15, B07/B13): nhận bộ lọc chi nhánh/ngày tùy chọn.
-- Dùng số liệu Inventory và gộp theo nguyên liệu, đơn vị khi xem nhiều chi nhánh.
SELECT ingredient_id, sum(received) AS received, sum(consumed) AS consumed,
       sum(remaining) AS remaining, unit
FROM fn_calculate_inventory(%(branch_id)s::text, %(date_from)s::date, %(date_to)s::date)
GROUP BY ingredient_id, unit ORDER BY ingredient_id;
