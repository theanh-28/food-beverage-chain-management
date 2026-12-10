# Hệ thống quản lý chuỗi thực phẩm và đồ uống

Nền tảng MVP cho đồ án Cơ sở dữ liệu. PostgreSQL là nguồn dữ liệu chính thức.

Thành viên muốn đọc và trình bày mã nguồn bắt đầu tại
[Hướng dẫn đọc source](docs/CODE_READING_GUIDE.md), gồm đường dẫn đến bốn bản
chú giải SQL và các test bảo vệ nghiệp vụ.

> Baseline đã nghiệm thu: **MVP_ACCEPTED / DATABASE_MVP_FROZEN** tại `ce0f455` (migration 001–005, 38 operation đã kích hoạt) và Phase 1 DB-02 đã merge tại `4b5a995` (migration 006). Migration `007_integrity_and_date_validation.sql` (Phase 2: DB-01, DB-03, DB-04, DB-08) đang chờ Tech Lead review; không chạy migration này trên database chính/demo trong giai đoạn review.

PR #10 đã được merge; `main` hiện là branch chính thức của MVP. Không áp dụng migration hay seed vào database chính nếu chưa có kế hoạch triển khai và backup được phê duyệt.

## Chạy toàn bộ hệ thống bằng Docker

```powershell
git clone https://github.com/theanh-28/food-beverage-chain-management.git
cd food-beverage-chain-management
Copy-Item .env.example .env
docker compose up --build
```

Yêu cầu: Docker Engine/Compose với PostgreSQL 17 trong `compose.yaml`, hoặc Python 3.12 + uv + PostgreSQL 17 khi chạy trực tiếp. Kiểm tra `.env` trước khi khởi động; giá trị trong `.env.example` chỉ dành cho môi trường thử nghiệm. Docker dùng hostname `db` cho `DATABASE_URL`; backend chạy trên máy chủ dùng `localhost`. Giao diện: http://localhost:8000. Swagger: http://localhost:8000/docs. Migration dùng checksum và không reset dữ liệu.

## Phát triển backend local với uv

Python chuẩn là 3.12, được ghim tại `.python-version`. Cài [uv](https://docs.astral.sh/uv/), sau đó chạy:

```powershell
uv sync --locked --extra dev
docker compose up -d db
$env:DATABASE_URL = "postgresql://fnb:fnb_dev_password@localhost:5432/fnb_chain"
uv run --locked python scripts/migrate.py
uv run uvicorn app.main:app --reload
```

Chạy kiểm thử bằng `uv run --locked pytest -q`, lint bằng `uv run --locked ruff check .` và frontend regression bằng `node --test tests/workflow_frontend.test.cjs`. Preview không cần PostgreSQL: đặt `APP_MODE=preview` trước khi chạy Uvicorn. Không commit `.venv`; `uv.lock` được commit để đồng bộ dependency.

Thành viên bắt đầu tại `docs/tasks/`, `docs/SQL_CONTRACTS.md` và Registry.

Giao diện `/employees` có các mục Chi nhánh, Nhân viên, Cây quản lý và Phân công; `/products` có Sản phẩm, Nguyên liệu và Công thức. Tạo chi nhánh bằng một form gồm cả hồ sơ người phụ trách. Cấp quyền trong chi tiết nhân viên sẽ thay toàn bộ tập quyền. Sửa công thức gửi toàn bộ danh sách nguyên liệu; sản phẩm đã có dòng bán có thể bị SQL từ chối thay công thức. Các giá trị decimal hiển thị từ chuỗi API; không nhập JSON thủ công trên hai trang này. Trạng thái nghiệm thu và checklist nằm trong `docs/IMPLEMENTATION_STATUS.md`.

Các trang còn lại: `/inventory` quản lý nhà cung cấp, phiếu nhập và tồn kho; `/sales` tạo và xử lý đơn; `/orders` tra cứu và chuyển trạng thái; `/` và `/analytics` hiển thị số liệu SQL. Khi lưu, giao diện đọc lại dữ liệu qua operation đã đăng ký. [Browser smoke CI](https://github.com/theanh-28/food-beverage-chain-management/actions/runs/47668238270) đã kiểm tra các luồng trình diễn chính trên database thử nghiệm.

## Khởi động MVP với dữ liệu mẫu

Chọn database thử nghiệm trống; script seed từ chối database có dữ liệu ngoài bộ mẫu. Không chạy seed trên database chính khi chưa có quyền triển khai và backup.

```bash
docker compose up -d --build
docker compose exec app uv run --locked python scripts/migrate.py
docker compose exec app uv run --locked python scripts/seed_demo.py
```

Mở `http://localhost:8000`. Seed chỉ chạy khi gọi lệnh riêng; chạy lại không tạo trùng. Có 3 chi nhánh `CN_DEMO_1`–`CN_DEMO_3`, 15 nhân viên, 20 sản phẩm, 15 nguyên liệu, 4 nhà cung cấp, 6 phiếu nhập và 60 đơn. Quản lý `NV_DEMO_01`, `NV_DEMO_06`, `NV_DEMO_11` lần lượt thuộc ba chi nhánh, có quyền `SELL`/`NHAP_HANG` và ca cho **ngày chạy seed**. Seed lặp lại không tự chuyển ca sang ngày mới. Trước buổi demo vào ngày khác, tạo ca hợp lệ bằng giao diện Phân công trên database demo hiện có, hoặc dựng một database demo mới và seed lại. Không xóa volume hay database của người dùng để xử lý ca cũ.

- `/employees`: xem nhân sự, quyền, phân công; thử thêm hoặc sửa trong chi nhánh mẫu.
- `/products`: xem đồ uống, topping, nguyên liệu và công thức; thử cập nhật danh mục chưa phát sinh hạn chế nghiệp vụ.
- `/inventory`: xem phiếu nhập, tồn kho và cảnh báo; tạo phiếu mới với quản lý đúng chi nhánh, nhà cung cấp đang hợp tác và nguyên liệu đang dùng.
- `/sales`: chọn chi nhánh và quản lý tương ứng, tạo đơn nháp, thêm món, xác nhận, thanh toán và hoàn tất. `/orders` tra cứu trạng thái.
- `/` và `/analytics`: đối chiếu doanh thu, số đơn, sản phẩm bán chạy và dòng tồn từ đơn mẫu đã thanh toán.
