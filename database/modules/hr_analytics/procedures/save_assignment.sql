-- Tạo hoặc cập nhật ca làm việc của nhân viên (R4).
-- Giờ kết thúc phải sau giờ bắt đầu và không được chồng ca (B04).
-- Hàm nghiệp vụ khóa nhân viên để tránh cấp trùng số phân công.
SELECT * FROM fn_hr_save_assignment(%(assignment)s::jsonb);
