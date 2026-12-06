-- Chức năng hr.save_permissions: thay toàn bộ quyền của một nhân viên.
-- Yêu cầu R2: quản lý quyền cùng hồ sơ nhân viên. Quy tắc B02 dùng tập quyền
-- này khi kiểm SELL hoặc NHAP_HANG; việc cấp quyền không tự tạo ca làm việc.
-- Đầu vào employee_id và mảng permissions JSONB; mảng rỗng thu hồi mọi quyền.
-- Kết quả trả về mã nhân viên và permission_count. Function khóa nhân viên,
-- xóa tập cũ rồi chèn tập mới trong cùng giao dịch.
SELECT * FROM fn_hr_save_permissions(%(employee_id)s, %(permissions)s::jsonb);
