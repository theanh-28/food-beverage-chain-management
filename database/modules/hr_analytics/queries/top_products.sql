-- Chức năng analytics.top_products: xếp sản phẩm bán chạy (yêu cầu R15).
-- Quy tắc B07: tiền hàng từng sản phẩm dùng giá chốt của dòng bán, không dùng
-- giá danh mục hiện tại. Chỉ xét đơn đã thanh toán theo ngày thanh toán.
-- branch_id, date_from, date_to là bộ lọc tùy chọn; NULL bỏ giới hạn tương ứng.
-- Kết quả gồm sản phẩm, tổng số lượng, tiền hàng trước giảm giá và rank.
SELECT * FROM fn_hr_top_products(%(branch_id)s, %(date_from)s, %(date_to)s)
ORDER BY rank, product_id;
