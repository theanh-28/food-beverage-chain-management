# Trạng thái triển khai

Trạng thái hiện tại: **M1_SQL_MODULES_INTEGRATED** và **SQL_PENDING**, không phải `PROJECT_COMPLETED`.

## Baseline và phạm vi M1

- Foundation đã hoàn thành trên `main` tại `4b9aff3790285ab847c8c48a8d01289e3180a00d`.
- Nhánh `integration/sql-modules` tập hợp snapshot đã review: HR & Analytics `82770480b3305d136a94f36f512f88c024f23a7f`, Inventory `db175f6c4997a85707f5c65cd87ceb09fae1dbc5`, Sales `43ea897cd2ac3397aa44d003ed7dc05f067a3054`.
- SQL contract của ba module đã được hợp nhất theo các quyết định được duyệt đến ngày 02/12/2026.
- DDL trong `hr_objects.sql`, `inventory_objects.sql`, `sales_objects.sql` vẫn là đề xuất. Chưa có migration nghiệp vụ, chưa bật operation runtime và toàn bộ 38 operation trong Registry vẫn `PENDING`.

## Bằng chứng kiểm thử M1

Môi trường: Python 3.12.16, uv 0.13.7, PostgreSQL 17 trong container thử nghiệm riêng dùng `tmpfs`; source hiện tại được bind vào container. Foundation 001–003 được áp dụng từ đầu trước khi chạy test.

| Kiểm tra | Kết quả |
|---|---|
| `uv sync --locked --extra dev` | PASS; 36 package resolved từ `uv.lock` |
| `python scripts/migrate.py` | PASS; áp dụng 001, 002, 003 |
| `pytest -q tests/test_inventory.py::test_inventory_sales_hr_end_to_end` | PASS; 1 passed, 1 warning |
| `pytest -q` | PASS; 58 passed, 1 warning |
| `ruff check .` | PASS |
| `git diff --check` | PASS sau khi bỏ một dòng trắng EOF cơ học trong `tests/test_api.py` |

Warning duy nhất là deprecation của alias `anyio.abc.BlockingPortal` trong Starlette TestClient. Snapshot Inventory mới hơn chỉ đổi README/comment SQL, nên không giải thích chênh lệch số test. Snapshot M1 hiện được pytest thu thập và chạy 58 test; báo cáo cũ 57 test không kèm danh sách collection để đối chiếu thêm. Không có skip trong kết quả M1.

Checksum SHA-256 của foundation giữ nguyên:

| Migration | SHA-256 |
|---|---|
| `001_create_tables.sql` | `87a25b4b7e599b97ff8287cbb9a8fd3bd8b03fd2f69183413c326f68f5e22d2e` |
| `002_base_constraints.sql` | `f4c21fb71e981af80362c87d950290b30cb790ddd735fcf9d385cf88586b835a` |
| `003_review_schema_alignment.sql` | `adfa9d39263619c259e5ac3aca9cd0f651eb841a5eca86a2bff5137c6f99aae2` |

## Coverage 38 operation

Ký hiệu: `API` = FastAPI/Executor thật; `SQL` = operation được gọi trực tiếp bằng Psycopg; `Thật` = dependency module khác dùng object thật; `Stub` = dependency module khác được mô phỏng; `N/A` = operation tự chứa, không có dependency liên module. PASS của suite không đồng nghĩa mọi operation đã có dependency thật.

| Operation | API | SQL | Dependency | Khoảng trống bằng chứng |
|---|:---:|:---:|---|---|
| `sales.list_orders` | Có | Có | Stub HR | Chưa chạy với HR thật |
| `sales.order_detail` | Có | Có | Stub HR | Chưa chạy với HR thật |
| `sales.create_draft` | Có | Có | Thật HR | — |
| `sales.add_line` | Có | Có | Thật HR + Inventory | — |
| `sales.update_line` | Có | Có | Stub HR | Chưa chạy với HR thật |
| `sales.delete_line` | Có | Có | Stub HR | Chưa chạy với HR thật |
| `sales.update_order` | Có | Có | Thật HR | — |
| `sales.confirm_order` | Có | Có | Thật HR + Inventory | — |
| `sales.pay_order` | Có | Có | Thật HR | — |
| `sales.change_status` | Có | Có | Thật HR | — |
| `inventory.list_products` | Có | — | N/A | — |
| `inventory.product_detail` | Có | — | N/A | — |
| `inventory.save_product` | Có | — | N/A | — |
| `inventory.list_ingredients` | Có | — | N/A | — |
| `inventory.save_ingredient` | Có | — | N/A | — |
| `inventory.save_recipe` | Có | — | Thật Sales | — |
| `inventory.list_suppliers` | Có | — | N/A | — |
| `inventory.save_supplier` | Có | — | N/A | — |
| `inventory.list_receipts` | Có | — | N/A | — |
| `inventory.receipt_detail` | Có | — | N/A | — |
| `inventory.create_receipt` | Có | — | Thật HR | — |
| `inventory.list_stock` | Có | — | Thật Sales | — |
| `inventory.update_threshold` | Có | — | N/A | — |
| `inventory.low_stock` | Có | — | Thật Sales | — |
| `hr.list_branches` | — | Có | N/A | Chưa gọi qua API |
| `hr.save_branch` | Có | Có | N/A | — |
| `hr.list_employees` | Có | Có | N/A | — |
| `hr.employee_detail` | — | Có | N/A | Chưa gọi qua API |
| `hr.save_employee` | Có | Có | N/A | — |
| `hr.management_tree` | — | Có | N/A | Chưa gọi qua API |
| `hr.list_permissions` | — | Có | N/A | Chưa gọi qua API |
| `hr.save_permissions` | Có | Có | N/A | — |
| `hr.list_assignments` | — | Có | N/A | Chưa gọi qua API |
| `hr.save_assignment` | Có | Có | N/A | — |
| `analytics.dashboard` | Có | Có | Thật Sales + Inventory | — |
| `analytics.revenue` | — | Có | Stub Sales | Chưa API/dependency thật |
| `analytics.top_products` | — | Có | Stub Sales | Chưa API/dependency thật |
| `analytics.inventory_flow` | — | Có | Stub Inventory | Chưa API/dependency thật |

## Khảo sát DDL trước M2

- HR & Analytics: 4 view, 8 function; cung cấp `fn_check_employee_permission`, đọc `fn_calculate_order_totals` khi thực thi Analytics.
- Inventory: 6 view, 11 function, 1 trigger và 1 sequence; cung cấp `fn_calculate_inventory`, gọi `fn_check_employee_permission` khi tạo phiếu và đọc Sales tables khi tính tiêu hao.
- Sales: 11 function và 1 sequence; cung cấp `fn_calculate_order_totals`, gọi `fn_check_employee_permission`, và chịu trigger công thức của Inventory khi ghi dòng bán.
- Không có procedure/index mới trong ba file. Tên object nội bộ có prefix module; ba tên dùng chung được giữ nguyên theo contract. Rủi ro collision còn lại là object đã tồn tại ngoài migration history: HR/Inventory dùng `CREATE` và sẽ lỗi, còn Sales dùng nhiều `CREATE OR REPLACE` nên có thể ghi đè definition không được quản lý.

Thứ tự cài đặt đề xuất để leader duyệt tại M2: trong một migration transaction, sau foundation, cài **HR & Analytics → Inventory → Sales**, rồi smoke-test cả ba hàm dùng chung trước commit. HR cung cấp kiểm quyền mà hai module ghi cần khi thực thi; Inventory cài trigger công thức trước khi Sales được mở; Analytics chỉ gọi hàm Sales/Inventory khi thực thi nên chỉ được bật sau khi cả ba đã cài. Đây là đề xuất kỹ thuật, chưa phải quyết định chia/sắp migration chính thức.

Rủi ro và preflight bắt buộc trước migration:

1. Database trống: ba DDL đã được suite cài thành công cùng foundation trong schema cô lập. Cần thêm rehearsal đúng thứ tự migration được leader chọn, không dùng fixture/stub.
2. Database có dữ liệu: kiểm tra collision trong `pg_proc`, `pg_views`, `pg_trigger`, `pg_class`; chạy toàn bộ DDL nguyên tử và không dùng `CASCADE` để xử lý collision.
3. `seq_sales_order_id` bắt đầu từ 1 và `fn_sales_create_draft` không retry khi mã `D` đã tồn tại: cần preflight mã đơn hiện có và phương án `setval`/khởi tạo sequence được leader duyệt.
4. `seq_inventory_receipt` cũng bắt đầu từ 1 nhưng function retry bằng `ON CONFLICT`; dữ liệu lịch sử lớn có thể gây nhiều vòng lặp. Cần preflight mã `PN` và cân nhắc đồng bộ sequence để tránh chi phí/rủi ro cạn sequence.
5. Trigger Inventory chỉ chặn insert/update mới. Dòng bán lịch sử thiếu công thức vẫn tồn tại và làm tiêu hao bị thiếu; cần truy vấn đối chiếu `dong_don` với `cong_thuc`, báo cáo số lượng và xin quyết định D2 về remediation trước khi bật báo cáo.
6. Rollback: chạy DDL trong một transaction trên bản sao dữ liệu đại diện; cố ý gây lỗi giữa migration để xác nhận không còn object/dấu vết checksum; backup/restore rehearsal trước mọi database có dữ liệu. Không hạ migration bằng `DROP ... CASCADE` tự động.

## Việc còn lại trước nghiệm thu/M2

- Leader duyệt cách chia và thứ tự migration, chiến lược đồng bộ hai sequence, và xử lý dữ liệu lịch sử thiếu công thức.
- Bổ sung rehearsal migration không stub trên database trống và bản sao dữ liệu đại diện sau khi có migration được duyệt.
- Bổ sung API/dependency-thật cho các ô còn khoảng trống nếu leader yêu cầu nghiệm thu đủ 38 operation ở mức end-to-end.
- Chỉ sau migration review, kiểm thử và phê duyệt riêng mới được chuyển Registry từ `PENDING` sang `IMPLEMENTED`.
