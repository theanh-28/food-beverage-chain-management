-- Xác nhận đơn nháp có ít nhất một món chính (R10, B06).
-- Kiểm tra quyền và ca làm việc trước khi xác nhận (B02).
-- Chốt giá của từng dòng theo giá danh mục tại thời điểm xác nhận (B07).
SELECT * FROM fn_sales_confirm_order(%(order_id)s::text, %(employee_id)s::text);
