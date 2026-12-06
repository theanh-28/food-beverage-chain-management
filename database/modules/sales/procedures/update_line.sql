-- Chức năng sales.update_line: sửa số lượng hoặc ghi chú một dòng đơn (R7).
-- Quy tắc B06: số lượng đồ uống vẫn là 1; B11: chỉ sửa đơn NHAP chưa trả.
-- Đầu vào order_id và line_no xác định chính xác dòng; quantity/note NULL
-- giữ giá trị cũ. Kết quả là dòng sau sửa. Function khóa đơn rồi khóa dòng,
-- không đổi sản phẩm, dòng cha hoặc don_gia_chot.
SELECT * FROM fn_sales_update_line(
    %(order_id)s::text, %(line_no)s::integer, %(quantity)s::integer, %(note)s::text
);
