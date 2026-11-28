# Hệ thống quản lý chuỗi thực phẩm và đồ uống

Nền tảng MVP cho đồ án Cơ sở dữ liệu. PostgreSQL là nguồn dữ liệu chính thức. Trạng thái: **MVP_FOUNDATION_READY**, **SQL_PENDING**.

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Giao diện: http://localhost:8000. Swagger: http://localhost:8000/docs. PostgreSQL bind `localhost:5432`. Migration dùng checksum và không reset dữ liệu. Kiểm thử: `docker compose exec app pytest -q`; lint: `docker compose exec app ruff check .`. Thành viên bắt đầu tại `docs/tasks/`, `docs/SQL_CONTRACTS.md` và Registry.
