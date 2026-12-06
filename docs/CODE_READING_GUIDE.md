# Hướng dẫn đọc source MVP

Đây là điểm bắt đầu cho thành viên cần giải thích mã nguồn khi bảo vệ đồ án.
Baseline nghiệp vụ đã nghiệm thu: `a7e48572036d6b97e739fa56c8981e191b3713df`.
Danh sách từng file và kết quả rà soát nằm tại [kiểm kê source](SOURCE_AUDIT.md).
PostgreSQL là nguồn dữ liệu chính thức; frontend chỉ dựng payload và trình bày
kết quả. Các bản chú giải là tài liệu đọc, không phải migration thực thi.

## Cấu trúc và thứ tự đọc

1. [Đặc tả database](DATABASE_SPEC.md), [quy tắc nghiệp vụ](BUSINESS_RULES.md)
   và [SQL contract](SQL_CONTRACTS.md): hiểu R1–R15/B01–B13, tên bảng và input/output.
2. [Schema chú giải](sql-reading/SCHEMA_ANNOTATED.md): 13 bảng, khóa, CHECK, FK,
   thay đổi của migration 003/005. Đọc cùng migration 001–005 trong
   `database/migrations/`; **không chỉnh migration cũ** vì runner kiểm SHA-256.
3. Object ba module: [HR & Analytics](sql-reading/HR_ANALYTICS_ANNOTATED.md),
   [Inventory](sql-reading/INVENTORY_ANNOTATED.md),
   [Sales](sql-reading/SALES_ANNOTATED.md). Đối chiếu source bất biến tại
   `database/modules/*/*_objects.sql` và section được cài trong migration 004.
4. `database/modules/*/{procedures,queries}/*.sql`: mỗi operation runtime gọi
   function/view hoặc truy vấn bảng. `database/technical/` dành cho metadata.
5. `app/db/registry.py` → `app/api/operations.py` → `app/db/executor.py`:
   allowlist, kiểm contract, bind tham số, transaction và serial hóa Decimal.
6. `app/api/system.py` và `scripts/migrate.py`: phân biệt `/health` với `/ready`,
   lịch sử migration và checksum. `app/main.py` nối route, template và static.
7. `app/static/js/{api,management,workflow}.js` cùng `app/templates/`:
   form tạo payload theo contract, chặn submit lặp, đọc lại kết quả từ SQL.
8. `scripts/seed_demo.py`, `scripts/mvp_acceptance.py`, `scripts/browser_smoke.py`
   và `tests/`: dữ liệu mẫu, đối chứng độc lập, browser và regression.

```mermaid
flowchart LR
  UI[Form Jinja + JavaScript] --> API[FastAPI operations]
  API --> REG[Registry allowlist + ParamSpec]
  REG --> EXE[Executor: file SQL + Psycopg bind]
  EXE --> DB[(PostgreSQL 17)]
  DB --> EXE --> API --> UI
```

`POST /api/operations/{operation_id}` nhận `params`; Registry quyết định file
SQL và tham số hợp lệ. Executor mở connection, chạy operation trong transaction,
commit nếu thành công hoặc rollback nếu lỗi. Function SQL bảo vệ nghiệp vụ;
API chỉ kiểm kiểu và ánh xạ lỗi. `GET` chỉ có cho query được cho phép.

## Module và kỹ thuật cần nắm

| Module | Nghiệp vụ | Kỹ thuật SQL nổi bật |
| --- | --- | --- |
| HR & Analytics | Chi nhánh, nhân viên, quyền, phân ca, dashboard, doanh thu | FK deferred, transaction tạo chi nhánh/người phụ trách, khóa chống chồng ca, Recursive CTE, view đơn đã thanh toán |
| Inventory | Danh mục, công thức, phiếu nhập, tồn và cảnh báo | JSONB validation, trigger công thức, khóa theo thứ tự, sequence, `UNION ALL` phát sinh nhập/tiêu hao, số dư trước kỳ |
| Sales | Đơn và dòng bán, topping, giảm giá, thanh toán, trạng thái | Advisory lock cấp số phục vụ, `FOR UPDATE`, giá chốt, numeric/Decimal, state machine |

Tồn kho tính theo **chi nhánh, nguyên liệu, đơn vị**; không cộng g và ml thành
một số lượng chung. Doanh thu theo ngày **thanh toán**; tiêu hao của đơn
`HOAN_TAT` theo ngày tạo đơn theo contract. `ton` chỉ lưu ngưỡng, không lưu
số lượng tồn suy diễn.

## Tìm bằng chứng

- Migration/frozen/parity/rollback: `tests/test_business_migration.py`.
- HR transaction, phân ca đồng thời, quyền: `tests/test_hr_analytics.py`.
- Inventory receipt nguyên tử, recipe race và tồn: `tests/test_inventory.py`.
- Sales state machine, giá chốt, thanh toán cạnh tranh: `tests/test_sales_sql.py`.
- API end to end 38 operation: `tests/test_business_api_acceptance.py`.
- Frontend định danh đơn, timezone, giao hàng: `tests/workflow_frontend.test.cjs`.
- Đối chứng SQL, seed và EXPLAIN: `scripts/mvp_acceptance.py`, kết quả tại
  [MVP acceptance](MVP_ACCEPTANCE.md).
- Browser với PostgreSQL thử nghiệm: `scripts/browser_smoke.py`.

Trước khi trình diễn, dựng database thử nghiệm mới hoặc chuẩn bị ca đúng ngày
cho nhân viên demo; seed idempotent không tự dời ca mỗi ngày. README có lệnh
khởi động. Database chính chưa được triển khai trong các checkpoint này.
