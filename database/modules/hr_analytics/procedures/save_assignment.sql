-- Chức năng hr.save_assignment: tạo hoặc sửa ca làm việc của nhân viên.
-- Yêu cầu R4: mỗi ca có ngày, giờ, nhiệm vụ và chi nhánh.
-- Quy tắc B04: giờ kết thúc sau giờ bắt đầu; không chồng ca kể cả khác chi nhánh.
-- Đầu vào assignment là object JSONB, assignment_no vắng thì cấp số mới;
-- kết quả trả về một dòng vw_hr_assignment. Function khóa nhân viên trước
-- khi cấp số và kiểm khoảng thời gian nửa mở để tránh tranh chấp đồng thời.
SELECT * FROM fn_hr_save_assignment(%(assignment)s::jsonb);
