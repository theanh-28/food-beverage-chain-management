# Trạng thái triển khai

`IMPLEMENTED`: schema foundation, migration runner/checksum, health/readiness, SQL executor/registry, `system.list_tables`, giao diện MVP, Preview Mode, test nền tảng và CI. `PENDING`: toàn bộ operation SQL nghiệp vụ trong registry cùng test module tương ứng. `TESTED` nghĩa là có test tự động; `VERIFIED` nghĩa là đã đối chiếu PostgreSQL; `BLOCKED` là bị chặn bởi phụ thuộc ngoài.

Các file trong `tests/fixtures/sql/` chỉ phục vụ kiểm thử API–Executor–PostgreSQL. Chúng không phải operation runtime, không xuất hiện trong Registry khi ứng dụng chạy và không được dùng làm SQL nghiệp vụ.

Trạng thái hiện tại là **MVP_FOUNDATION_READY** và **SQL_PENDING**, không phải `PROJECT_COMPLETED`.
