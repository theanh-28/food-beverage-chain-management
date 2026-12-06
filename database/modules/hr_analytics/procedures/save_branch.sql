-- Tạo hoặc cập nhật chi nhánh và người phụ trách (R1).
-- Người phụ trách phải đang làm việc tại chính chi nhánh đó.
-- Khi tạo mới, chi nhánh và nhân viên phụ trách được lưu trong cùng giao dịch.
SELECT * FROM fn_hr_save_branch(%(branch)s::jsonb);
