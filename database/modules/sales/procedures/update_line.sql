-- Sửa số lượng hoặc ghi chú của dòng món trong đơn nháp (R7).
-- Không thay đổi sản phẩm, dòng cha hoặc đơn giá đã lưu.
-- Số lượng của dòng đồ uống luôn bằng 1 (B06).
SELECT * FROM fn_sales_update_line(
    %(order_id)s::text, %(line_no)s::integer, %(quantity)s::integer, %(note)s::text
);
