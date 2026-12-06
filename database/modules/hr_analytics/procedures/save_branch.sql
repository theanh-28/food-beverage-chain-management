-- Chức năng hr.save_branch: tạo hoặc sửa chi nhánh và người phụ trách.
-- Yêu cầu R1: một chi nhánh có người phụ trách đang làm tại chính chi nhánh đó.
-- Đầu vào branch là object JSONB; khi tạo có hồ sơ manager mới, khi sửa có thể
-- chỉ truyền mã manager. Kết quả trả về là một dòng vw_hr_branch.
-- fn_hr_save_branch ghi cả chi nhánh và nhân viên trong cùng giao dịch;
-- khóa ngoại hoãn kiểm tra đến lúc commit, lỗi một phía hoàn tác cả hai.
SELECT * FROM fn_hr_save_branch(%(branch)s::jsonb);
