# Quy trình đóng góp

`main` chỉ chứa phiên bản đã nghiệm thu. Thành viên tạo nhánh `feat/sql-sales`, `feat/sql-inventory` hoặc `feat/sql-hr-analytics`, không push trực tiếp `main` và không force push. Mỗi operation cần SQL, contract, test và Pull Request. Không tự ý đổi schema foundation; migration mới và contract phải được leader review. Không xóa test/nới ràng buộc để CI pass, không commit secret hay file cấu hình AI.
