-- Tổng hợp doanh thu, số đơn đã thanh toán, cảnh báo tồn
-- và sản phẩm bán chạy nhất (R15).
WITH payments AS (
    -- Tính doanh thu từ số tiền phải trả sau giảm giá của mỗi đơn.
    SELECT count(*) AS order_count, coalesce(sum(t.amount_due), 0) AS revenue
    FROM vw_hr_paid_orders o
    CROSS JOIN LATERAL fn_calculate_order_totals(o.order_id) t
    WHERE (%(branch_id)s::text IS NULL OR o.branch_id = %(branch_id)s)
      AND (%(date_from)s::date IS NULL OR o.paid_on >= %(date_from)s)
      AND (%(date_to)s::date IS NULL OR o.paid_on <= %(date_to)s)
), low_stock AS (
    -- Đếm các cặp chi nhánh và nguyên liệu có lượng tồn dưới ngưỡng.
    SELECT count(*) AS low_stock_count
    FROM fn_calculate_inventory(%(branch_id)s::text, %(date_from)s::date, %(date_to)s::date) i
    LEFT JOIN ton ON ton.ma_cn = i.branch_id AND ton.ma_nl = i.ingredient_id
    WHERE i.remaining < COALESCE(ton.nguong_toi_thieu, 0)
), top_product AS (
    SELECT product_id, product_name FROM fn_hr_top_products(%(branch_id)s, %(date_from)s, %(date_to)s)
    -- Khi nhiều sản phẩm đồng hạng, chọn sản phẩm có mã nhỏ nhất.
    ORDER BY rank, product_id LIMIT 1
)
SELECT revenue, order_count, low_stock_count, product_id AS top_product_id, product_name AS top_product_name
-- Dùng LEFT JOIN để vẫn trả dòng tổng quan khi chưa có sản phẩm bán chạy.
FROM payments CROSS JOIN low_stock LEFT JOIN top_product ON true;
