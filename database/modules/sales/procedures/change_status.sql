-- Chức năng sales.change_status: chế biến, hoàn tất hoặc hủy đơn (R10).
-- Quy tắc B02: nhân viên cần SELL/ca đúng chi nhánh. B10/B11: đơn đã trả
-- mới vào chế biến/hoàn tất; chỉ đơn NHAP hoặc DA_XAC_NHAN chưa trả được hủy.
-- Đầu vào order_id, status đích, employee_id; kết quả gồm trạng thái đơn
-- và thanh toán. Function khóa đơn, kiểm quyền rồi xét quy tắc chuyển trạng thái.
SELECT * FROM fn_sales_change_status(
    %(order_id)s::text, %(status)s::text, %(employee_id)s::text
);
