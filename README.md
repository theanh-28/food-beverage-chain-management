# Hệ thống quản lý chuỗi thực phẩm và đồ uống

Nền tảng MVP cho đồ án Cơ sở dữ liệu. PostgreSQL là nguồn dữ liệu chính thức.

> Trạng thái hiện tại: **M3_BACKEND_READY**. 38 operation backend đã kích hoạt; frontend M4 và database chính chưa được nâng cấp.

## Chạy toàn bộ hệ thống bằng Docker

```powershell
git clone https://github.com/theanh-28/food-beverage-chain-management.git
cd food-beverage-chain-management
Copy-Item .env.example .env
docker compose up --build
```

Giao diện: http://localhost:8000. Swagger: http://localhost:8000/docs. PostgreSQL bind `localhost:5432`. Migration dùng checksum và không reset dữ liệu. Kiểm thử: `docker compose exec app pytest -q`; lint: `docker compose exec app ruff check .`.

## Phát triển backend local với uv

Python chuẩn là 3.12, được ghim tại `.python-version`. Cài [uv](https://docs.astral.sh/uv/), sau đó chạy:

```powershell
uv sync --locked --extra dev
docker compose up -d db
$env:DATABASE_URL = "postgresql://fnb:fnb_dev_password@localhost:5432/fnb_chain"
uv run python scripts/migrate.py
uv run uvicorn app.main:app --reload
```

Trong Docker, hostname là `db`; khi backend chạy trực tiếp trên Windows, dùng `localhost`. Chạy kiểm thử local bằng `uv run pytest -q` và lint bằng `uv run ruff check .`. Preview không cần PostgreSQL: đặt `APP_MODE=preview` trước khi chạy Uvicorn. Không commit `.venv`; `uv.lock` được commit để đồng bộ dependency.

Thành viên bắt đầu tại `docs/tasks/`, `docs/SQL_CONTRACTS.md` và Registry.

Giao diện M4A đang nghiệm thu: `/employees` có các mục Chi nhánh, Nhân viên, Cây quản lý và Phân công; `/products` có Sản phẩm, Nguyên liệu và Công thức. Tạo chi nhánh bằng một form gồm cả hồ sơ người phụ trách. Cấp quyền trong chi tiết nhân viên sẽ thay toàn bộ tập quyền. Sửa công thức gửi toàn bộ danh sách nguyên liệu; sản phẩm đã có dòng bán có thể bị SQL từ chối thay công thức. Các giá trị decimal hiển thị từ chuỗi API; không nhập JSON thủ công trên hai trang này. Trạng thái nghiệm thu và checklist nằm trong `docs/IMPLEMENTATION_STATUS.md`.

Các trang còn lại: `/inventory` quản lý nhà cung cấp, phiếu nhập và tồn kho; `/sales` tạo và xử lý đơn; `/orders` tra cứu và chuyển trạng thái; `/` và `/analytics` hiển thị số liệu SQL. Khi lưu, giao diện đọc lại dữ liệu qua operation đã đăng ký. Nghiệm thu browser được hoãn đến giai đoạn nghiệm thu sản phẩm cuối cùng.
