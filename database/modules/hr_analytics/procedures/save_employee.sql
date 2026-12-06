-- Chức năng hr.save_employee: tạo hoặc cập nhật một hồ sơ nhân viên.
-- Yêu cầu R2/R3: lưu nhân viên cùng chi nhánh và cấp trên tùy chọn.
-- Quy tắc B03: không cho tự quản lý hoặc tạo chu trình cấp trên nhiều người.
-- Đầu vào employee là object JSONB; trường không truyền giữ giá trị cũ.
-- Kết quả trả về một dòng vw_hr_employee; function khóa cây quản lý trước khi ghi.
SELECT * FROM fn_hr_save_employee(%(employee)s::jsonb);
