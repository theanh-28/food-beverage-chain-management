-- Chức năng analytics.dashboard: đọc một dòng tổng quan (yêu cầu R15).
-- Quy tắc B07/B13: tồn suy diễn từ nhập hàng, công thức và đơn hoàn tất;
-- không lưu lượng tồn dư thừa. Doanh thu chỉ tính đơn đã thanh toán.
-- branch_id, date_from, date_to là bộ lọc tùy chọn; NULL bỏ giới hạn tương ứng.
-- Kết quả gồm doanh thu, số đơn, số cặp dưới ngưỡng và sản phẩm bán chạy nhất.
-- Ngày doanh thu là ngày thanh toán tại Việt Nam. CTE payments gọi tổng tiền
-- của Sales; low_stock gọi Inventory; top_product gọi báo cáo HR.
WITH payments AS (
    -- Sales cung cấp số phải trả chính thức của mỗi đơn.
    SELECT count(*) AS order_count, coalesce(sum(t.amount_due), 0) AS revenue
    FROM vw_hr_paid_orders o
    CROSS JOIN LATERAL fn_calculate_order_totals(o.order_id) t
    WHERE (%(branch_id)s::text IS NULL OR o.branch_id = %(branch_id)s)
      AND (%(date_from)s::date IS NULL OR o.paid_on >= %(date_from)s)
      AND (%(date_to)s::date IS NULL OR o.paid_on <= %(date_to)s)
), low_stock AS (
    -- Đếm các cặp từ Inventory; theo quyết định D2-02, cặp chưa cấu hình
    -- trong ton có ngưỡng mặc định 0 và chỉ cảnh báo khi tồn nhỏ hơn ngưỡng.
    SELECT count(*) AS low_stock_count
    FROM fn_calculate_inventory(%(branch_id)s::text, %(date_from)s::date, %(date_to)s::date) i
    LEFT JOIN ton ON ton.ma_cn = i.branch_id AND ton.ma_nl = i.ingredient_id
    WHERE i.remaining < COALESCE(ton.nguong_toi_thieu, 0)
), top_product AS (
    SELECT product_id, product_name FROM fn_hr_top_products(%(branch_id)s, %(date_from)s, %(date_to)s)
    -- Khi đồng hạng, chọn mã sản phẩm nhỏ nhất.
    ORDER BY rank, product_id LIMIT 1
)
SELECT revenue, order_count, low_stock_count, product_id AS top_product_id, product_name AS top_product_name
-- LEFT JOIN giữ dòng tổng quan kể cả khi chưa có sản phẩm bán chạy.
FROM payments CROSS JOIN low_stock LEFT JOIN top_product ON true;
