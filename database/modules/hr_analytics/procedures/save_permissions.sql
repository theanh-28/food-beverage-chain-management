-- Thay toàn bộ quyền thao tác của một nhân viên trong cùng giao dịch (R2).
-- Quyền này được dùng để kiểm tra khi bán hoặc nhập hàng, không tự tạo ca làm việc (B02).
-- Truyền mảng rỗng để thu hồi toàn bộ quyền hiện có.
SELECT * FROM fn_hr_save_permissions(%(employee_id)s, %(permissions)s::jsonb);
