-- Chức năng sales.confirm_order: xác nhận đơn NHAP chưa trả (R7/R10).
-- Quy tắc B02: nhân viên cần quyền SELL/ca đúng chi nhánh; B06: đơn phải
-- có món chính; B07: giá của từng dòng được chốt theo danh mục khi xác nhận.
-- Đầu vào order_id, employee_id; kết quả gồm trạng thái, thời điểm xác nhận
-- và tiền hàng/giảm thực tế/phải trả. Function khóa đơn trước khi kiểm quyền
-- và ghi trạng thái DA_XAC_NHAN trong cùng giao dịch.
SELECT * FROM fn_sales_confirm_order(%(order_id)s::text, %(employee_id)s::text);
