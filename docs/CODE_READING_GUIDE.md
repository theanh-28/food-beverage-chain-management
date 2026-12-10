# Hướng dẫn đọc mã nguồn MVP

Đây là điểm bắt đầu cho thành viên cần giải thích mã nguồn khi bảo vệ đồ án.
Baseline nghiệp vụ đã nghiệm thu: `a7e48572036d6b97e739fa56c8981e191b3713df`.
Danh sách từng file và kết quả rà soát nằm tại [kiểm kê mã nguồn](SOURCE_AUDIT.md).
PostgreSQL là nguồn dữ liệu chính thức; giao diện chỉ dựng dữ liệu gửi đi và trình bày
kết quả. Các bản chú giải là tài liệu đọc, không phải migration thực thi.

## Cấu trúc và thứ tự đọc

1. [Đặc tả database](DATABASE_SPEC.md), [quy tắc nghiệp vụ](BUSINESS_RULES.md)
   và [hợp đồng SQL](SQL_CONTRACTS.md): hiểu R1–R15/B01–B13, tên bảng, đầu vào và kết quả.
2. [Schema chú giải](sql-reading/SCHEMA_ANNOTATED.md): 13 bảng, khóa, CHECK, FK,
   thay đổi của migration 003/005 và CHECK bổ sung tại 007. Đọc cùng migration 001–005, 007 trong
   `database/migrations/`; **không chỉnh migration cũ** vì trình chạy migration kiểm tra SHA-256.
3. Object ba module: [HR & Analytics](sql-reading/HR_ANALYTICS_ANNOTATED.md),
   [Inventory](sql-reading/INVENTORY_ANNOTATED.md),
   [Sales](sql-reading/SALES_ANNOTATED.md). Đối chiếu mã nguồn bất biến tại
   `database/modules/*/*_objects.sql` và phần được cài trong migration 004;
   ba file `*_objects.sql` là snapshot lịch sử, không phải mọi definition runtime mới nhất.
   `fn_sales_update_order` có definition runtime tại migration 006.
   Bảy function `fn_hr_save_employee`, `fn_hr_save_branch`, `fn_hr_save_assignment`,
   `fn_check_employee_permission`, `fn_hr_revenue`, `fn_hr_top_products` và
   `fn_calculate_inventory` có definition runtime tại migration 007.
   `fn_sales_confirm_order` có definition runtime tại migration 008; các file
   module và migration 004 chỉ là snapshot lịch sử đối với các function đã được thay.
   Các function không bị thay thế giữ definition từ migration 004; không chạy lại snapshot 004.
4. `database/modules/*/{procedures,queries}/*.sql`: mỗi operation khi thực thi gọi
   function/view hoặc truy vấn bảng. `database/technical/` dành cho siêu dữ liệu.
5. `app/db/registry.py` → `app/api/operations.py` → `app/db/executor.py`:
   danh sách được phép, kiểm tra hợp đồng tham số, gắn tham số, giao dịch và tuần tự hóa Decimal.
6. `app/api/system.py` và `scripts/migrate.py`: phân biệt `/health` với `/ready`,
   lịch sử migration và checksum. `app/main.py` nối route, template và static.
7. `app/static/js/{api,management,workflow}.js` cùng `app/templates/`:
   biểu mẫu tạo dữ liệu gửi đi theo hợp đồng tham số, chặn gửi lặp, đọc lại kết quả từ SQL.
8. `scripts/seed_demo.py`, `scripts/mvp_acceptance.py`, `scripts/browser_smoke.py`
   và `tests/`: dữ liệu mẫu, đối chứng độc lập, kiểm thử trình duyệt và kiểm thử hồi quy.

```mermaid
flowchart LR
  UI[Biểu mẫu Jinja + JavaScript] --> API[FastAPI operations]
  API --> REG[Registry danh sách được phép + ParamSpec]
  REG --> EXE[Executor: file SQL + Psycopg]
  EXE --> DB[(PostgreSQL 17)]
  DB --> EXE --> API --> UI
```

`POST /api/operations/{operation_id}` nhận `params`; Registry quyết định file
SQL và tham số hợp lệ. Executor mở kết nối, chạy operation trong giao dịch,
xác nhận nếu thành công hoặc hoàn tác nếu lỗi. Function SQL bảo vệ nghiệp vụ;
API chỉ kiểm tra kiểu và ánh xạ lỗi. `GET` chỉ có cho truy vấn được cho phép.

## Module và kỹ thuật cần nắm

| Module | Nghiệp vụ | Kỹ thuật SQL nổi bật |
| --- | --- | --- |
| HR & Analytics | Chi nhánh, nhân viên, quyền, phân ca, tổng quan, doanh thu | Khóa ngoại hoãn kiểm tra, giao dịch tạo chi nhánh/người phụ trách, khóa chống chồng ca, Recursive CTE, view đơn đã thanh toán |
| Inventory | Danh mục, công thức, phiếu nhập, tồn và cảnh báo | Kiểm tra JSONB, trigger công thức, khóa theo thứ tự, sequence, `UNION ALL` phát sinh nhập/tiêu hao, số dư trước kỳ |
| Sales | Đơn và dòng bán, topping, giảm giá, thanh toán, trạng thái | Khóa tư vấn cấp số phục vụ, `FOR UPDATE`, giá chốt, numeric/Decimal, quy tắc chuyển trạng thái |

Tồn kho tính theo **chi nhánh, nguyên liệu, đơn vị**; không cộng g và ml thành
một số lượng chung. Doanh thu theo ngày **thanh toán**; tiêu hao của đơn
`HOAN_TAT` theo ngày tạo đơn theo quy định. `ton` chỉ lưu ngưỡng, không lưu
số lượng tồn suy diễn.

## Tìm bằng chứng

- Migration/bất biến/đồng nhất/hoàn tác: `tests/test_business_migration.py`.
- Giao dịch HR, phân ca đồng thời, quyền: `tests/test_hr_analytics.py`.
- Phiếu nhập nguyên tử, tranh chấp công thức và tồn: `tests/test_inventory.py`.
- Quy tắc chuyển trạng thái bán hàng, giá chốt, thanh toán đồng thời: `tests/test_sales_sql.py`.
- API toàn trình 38 operation: `tests/test_business_api_acceptance.py`.
- Giao diện giữ định danh đơn, múi giờ, giao hàng: `tests/workflow_frontend.test.cjs`.
- Đối chứng SQL, dữ liệu mẫu và EXPLAIN: `scripts/mvp_acceptance.py`, kết quả tại
  [MVP acceptance](MVP_ACCEPTANCE.md).
- Trình duyệt với PostgreSQL thử nghiệm: `scripts/browser_smoke.py`.

## Quy ước chú thích trong mã nguồn

Nội dung nghiệp vụ được viết bằng tiếng Việt trước, mã yêu cầu R và quy tắc B
được đặt trong ngoặc để truy vết. Comment trong mã nguồn tập trung vào mục đích,
lý do kỹ thuật và điều kiện quan trọng; giải thích chuyên sâu được trình bày
trong tài liệu chú giải SQL.

## Thuật ngữ dùng khi đọc mã

- **R1–R15** là mã yêu cầu nghiệp vụ; **B01–B13** là mã quy tắc nghiệp vụ.
  Mã giúp truy vết, còn nội dung đầy đủ nằm trong
  [DATABASE_SPEC.md](DATABASE_SPEC.md) và [BUSINESS_RULES.md](BUSINESS_RULES.md).
- **Khóa chính (Primary Key, PK)** xác định một hàng; **khóa ngoại (Foreign Key, FK)**
  bảo vệ tham chiếu giữa các bảng. Khóa ghép dùng nhiều cột để định danh hoặc
  bảo vệ một quan hệ trong đúng phạm vi đơn hàng, chi nhánh hay phiếu nhập.
- **Giao dịch (transaction)** gộp nhiều thao tác thành một lần xác nhận.
  **Hoàn tác (rollback)** đưa dữ liệu đã ghi trong giao dịch lỗi về trạng thái trước đó.
- **Khóa cấp dòng (row-level locking)** buộc các giao dịch cùng sửa một hàng
  phải chờ nhau. **Khóa tư vấn (advisory lock)** được dùng khi cấp số phục vụ
  theo chi nhánh và ngày, kể cả lúc chưa có hàng đơn nào để khóa.
- **Recursive CTE** là truy vấn đệ quy dùng để duyệt cây quản lý nhân viên.
  **JSONB** là kiểu dữ liệu JSON của PostgreSQL; **Decimal/numeric** giữ phép
  tính tiền chính xác theo hệ thập phân.
- **Registry** là danh sách các operation API được phép chạy. **Executor**
  đọc file SQL tương ứng và gắn tham số bằng Psycopg, thay vì nhận SQL tự do.

Trước khi trình diễn, dựng cơ sở dữ liệu thử nghiệm mới hoặc chuẩn bị ca đúng ngày
cho nhân viên mẫu; lệnh tạo dữ liệu mẫu chạy lại không trùng không tự dời ca mỗi ngày.
README có lệnh khởi động. Cơ sở dữ liệu chính chưa được triển khai trong các giai đoạn này.
