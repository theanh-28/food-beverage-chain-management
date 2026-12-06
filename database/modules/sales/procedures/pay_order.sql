-- Chức năng sales.pay_order: ghi thanh toán đúng một lần (yêu cầu R9).
-- Quy tắc B10/B11: chỉ đơn DA_XAC_NHAN chưa trả được thanh toán;
-- giao dịch sau phải chờ khóa dòng rồi đọc trạng thái mới, không trả lần hai.
-- Đầu vào order_id, payment_method và reference tùy chọn; CHUYEN_KHOAN
-- buộc có mã tham chiếu. Kết quả gồm trạng thái trả, paid_at và amount_due.
-- Function khóa cấp dòng don_hang trong giao dịch READ COMMITTED.
SELECT * FROM fn_sales_pay_order(
    %(order_id)s::text, %(payment_method)s::text, %(reference)s::text
);
