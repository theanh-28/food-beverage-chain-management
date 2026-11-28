# Quy trình đóng góp

`main` chỉ chứa phiên bản đã nghiệm thu. Thành viên tạo nhánh `feat/sql-sales`, `feat/sql-inventory` hoặc `feat/sql-hr-analytics`, không push trực tiếp `main` và không force push. Mỗi operation cần SQL, contract, test và Pull Request. Không tự ý đổi schema foundation; migration mới và contract phải được leader review. Không xóa test/nới ràng buộc để CI pass, không commit secret hay file cấu hình AI.

Dùng Python 3.12 và `uv sync --locked --extra dev` để tạo `.venv` từ `uv.lock`. Khi chạy backend local, khởi động riêng database bằng `docker compose up -d db` và dùng `DATABASE_URL` với host `localhost`; app trong Docker dùng host `db`. Chạy `uv run pytest -q` và `uv run ruff check .` trước PR.
