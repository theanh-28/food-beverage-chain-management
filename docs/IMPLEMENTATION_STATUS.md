# Trạng thái triển khai

## Hardening nộp bài (DB-05, DB-09) đang review

Baseline `aa6cb542fe1e2b13e6d9d50e6546f240e822dcf9` đã merge Phase 1 và
Phase 2. Migration 008 chỉ thay `fn_sales_confirm_order` để kiểm tra lại sản phẩm
trước xác nhận; `inventory.receipt_detail` tính thành tiền/tổng phiếu khi đọc.
Chưa triển khai migration 008 vào database chính/demo. DB-10 về đồng bộ quyền và
phân công liên module còn hoãn; DB-06 và DB-07 không đổi.
Trên PostgreSQL 17 cách ly, RED ở 001–007 nhận sai sản phẩm `NGUNG_BAN` và thiếu
`line_amount`; GREEN sau 008 và truy vấn mới đạt 311 Pytest passed (1 warning
Starlette), Node 4/4, Ruff và `mvp_acceptance.py` PASS. Migration cài mới,
nâng cấp 007→008 và replay không đổi dữ liệu/sequence đã được kiểm thử.

## Hardening Phase 2 (DB-01, DB-03, DB-04, DB-08) — đã nghiệm thu và merge

Baseline Phase 2: `4b5a99561bf6652fcbc1cfa7806a3ad8293a7607` (Phase 1 DB-02 đã merge vào `main`). PR #13 đã merge tại `aa6cb542fe1e2b13e6d9d50e6546f240e822dcf9`.
Migration `007_integrity_and_date_validation.sql` bổ sung 2 CHECK giảm giá ở cấp bảng `don_hang` (F01),
15 CHECK văn bản bắt buộc không rỗng/khoảng trắng (F02), quy tắc mốc ngày HR và 2 `reason_code`
`EMPLOYEE_NOT_STARTED`, `BRANCH_NOT_OPENED` trong 4 function HR (F03), cùng kiểm tra khoảng ngày
đảo ngược tại 3 function SQL và biên API cho 6 operation danh sách/thống kê (F04).
Không đổi 13 bảng, 43 object nghiệp vụ, 38 operation hay migration 001–006.

## Hardening DB-02 (Phase 1 — đã merge)

Baseline `ce0f455` là **MVP_ACCEPTED / DATABASE_MVP_FROZEN**. Migration 006
chỉ sửa kiểm tra miền numeric trước coercion trong hai function HR/Sales;
không đổi migration 001–005, module snapshot, schema hay Registry. Tại checkpoint
review Phase 1, bản vá còn chờ Tech Lead/Human Owner nghiệm thu và chưa triển khai
lên database chính/demo; Phase 1 về sau đã được merge. Bằng chứng
kiểm thử của PR được ghi riêng; các số liệu lịch sử dưới đây giữ nguyên.

Rehearsal trên PostgreSQL 17 cách ly: RED trên 001–005 chứng minh salary
`-0.001` và discount `100.001%` được nhận sai; GREEN sau 006 và bộ kiểm thử
đầy đủ đạt **138 passed, 0 failed, 0 skipped** (1 warning từ Starlette),
Ruff PASS, 4 Node regression PASS, `scripts/mvp_acceptance.py` PASS.
Fresh install, upgrade từ 001–005 có dữ liệu, replay, checksum 001–006,
readiness thiếu/sai checksum 006 và bảo toàn sequence đều được kiểm tra.
`uv sync --locked --extra dev` đạt trong container; Python `.venv` trên máy
Windows thử nghiệm bị Application Control chặn nên không có kết quả uv local.
CI trên HEAD cuối cùng chỉ được ghi nhận sau khi PR chạy xong.

Trạng thái hiện hành sau PR #10: **MVP_ACCEPTED**, **MAIN_MERGED** và
**DATABASE_MVP_FROZEN**. Baseline nghiệp vụ `a7e48572036d6b97e739fa56c8981e191b3713df`:
13 bảng, 38/38 operation IMPLEMENTED, 100 pytest PASS, 4 Node regression PASS,
SQL acceptance PASS và browser smoke PASS trên PostgreSQL CI cách ly. Nhiệm vụ
readability chỉ thêm chú giải/định dạng; chưa triển khai database chính.
Xem [hướng dẫn đọc source](CODE_READING_GUIDE.md). Các đoạn dưới đây là lịch
sử checkpoint và giữ nguyên trạng thái tại thời điểm được ghi.

Trạng thái tại checkpoint migration 005: **DATABASE_MVP_FROZEN** cho baseline CSDL đồ án; khi đó chưa phải `PROJECT_COMPLETED`. Database demo/chính chưa được nâng cấp trong checkpoint này; browser verification khi đó **DEFERRED**.

## Checkpoint migration 005 và B08

- Leader đã duyệt `005_nonempty_identifiers.sql`: preflight dưới khóa bảng, từ chối dữ liệu vi phạm, thêm 8 CHECK cho mã gốc/mã quyền; không tự sửa dữ liệu, không đổi 001–004, không thêm quy tắc tiền tố. `/ready` kiểm tra history/checksum 004–005, 43 object và đúng 8 CHECK đã validate.
- B08 được thống nhất theo SQL hiện tại: giảm giá phần trăm làm tròn đến **hai chữ số thập phân**. R1–R15/B01–B13 được đối chiếu trong `BUSINESS_RULES.md`.
- Rehearsal PostgreSQL 17 cách ly: cài mới 001–005, nâng cấp 001–004 có dữ liệu hợp lệ, từ chối dữ liệu cũ rỗng/whitespace và rollback, từ chối INSERT mã rỗng, dấu cách, tab/xuống dòng và Unicode whitespace, readiness từ chối thiếu/sai 005 hoặc CHECK; focused suite PASS. Seed tiếng Việt sau 005 thành công và chạy lại không tạo trùng.
- Migration 005 SHA-256: `853ef06faaa69952b14cbdb0128b057c34dd8e3a20c806fb30c4cf6cb59cddc6`.
- Vòng cuối trên PostgreSQL 17 cách ly: **100 passed, 1 warning**, không skip (tăng 15 test tập trung so với baseline 85); Ruff và `git diff --check` PASS. Checksum 001–004 không đổi. Không kiểm thử frontend/browser tại checkpoint này.

## Checkpoint khảo sát B01/B08 trước phê duyệt (03/12/2026, lịch sử)

- 13 bảng foundation, migration 001–004, 43 object nghiệp vụ và 38 operation runtime giữ nguyên. Bảng đối chiếu R1–R15/B01–B13 với bảng, constraint, function, trigger và test nằm ở `BUSINESS_RULES.md`.
- B01 là khoảng trống đã xác minh: trên PostgreSQL 17 cách ly, INSERT `nguyen_lieu.ma_nl=''` và `'   '` đều thành công trong transaction thử nghiệm rồi ROLLBACK. PK/UNIQUE chỉ bảo đảm duy nhất. Đề xuất CHECK tối thiểu trong migration mới và preflight dữ liệu hiện có; **chờ leader duyệt**, chưa tạo migration hoặc sửa schema.
- B08: `fn_calculate_order_totals` làm tròn giảm giá phần trăm đến hai chữ số thập phân; ví dụ `14.20 × 5.25%` cho `0.75`, làm tròn đến đồng sẽ là `1`. Đề xuất sửa mô tả báo cáo theo SQL hiện hành, không đổi thuật toán. R12 và R14 được làm rõ trong `BUSINESS_RULES.md`, `DATABASE_SPEC.md`, `SQL_CONTRACTS.md`.
- Seed mới tạo ca lịch sử cho quản lý đúng 20 ngày/3 chi nhánh, tổng 75 ca. Rehearsal tạm: migration 001–004 PASS; seed 3 chi nhánh/15 nhân viên/20 sản phẩm/15 nguyên liệu/4 NCC/6 phiếu/60 đơn PASS, chạy lại không trùng. Cả 60 đơn và 6 phiếu đều được `fn_check_employee_permission` chấp nhận đúng thời điểm; không có sản phẩm/dòng bán thiếu công thức, topping sai loại, giá chốt lệch giá mẫu hoặc tổng đơn âm. Biên `numeric(14,2)` và `numeric(14,3)` tại giới hạn PASS, vượt giới hạn bị PostgreSQL từ chối.
- Full suite trên PostgreSQL 17 cách ly: **85 passed, 1 warning** (Starlette/AnyIO có sẵn), không skip; Ruff và `git diff --check` PASS. Checksum SHA-256 của migration 001–004 không đổi so với bảng bên dưới. Không chạy kiểm thử frontend ở checkpoint này.
- Nghiệm thu browser vẫn **DEFERRED** theo quyết định leader; database demo đang phục vụ sản phẩm không bị tác động. Chưa tuyên bố chốt B01 hoàn toàn trước quyết định migration.

Frontend đã có control cho 38 operation. Script `scripts/seed_demo.py` chạy thủ công sau migration 001–004, tạo dữ liệu tiếng Việt trên database trống và từ chối database có dữ liệu khác bộ seed. Rehearsal PostgreSQL 17 cách ly: 3 chi nhánh, 15 nhân viên, 20 sản phẩm, 15 nguyên liệu, 4 nhà cung cấp, 6 phiếu nhập, 60 đơn; chạy lại không tạo trùng. API danh sách, tồn, cảnh báo và dashboard có dữ liệu. Nghiệm thu thao tác browser được leader hoãn đến nghiệm thu sản phẩm cuối cùng (**DEFERRED**, không phải PASS). Database chính chưa được seed hay nâng cấp trong nhiệm vụ này.

> Mốc M3B: **M3_BACKEND_READY** với 38 operation `IMPLEMENTED`. Database chính chưa được nâng cấp.

## Giao diện MVP và nghiệm thu còn lại

Frontend các trang `/inventory`, `/sales`, `/orders`, `/` và `/analytics` đã có control nghiệp vụ cho 8 Inventory, 10 Sales và 4 Analytics operation còn lại. Browser verification của toàn bộ frontend được leader hoãn tới nghiệm thu sản phẩm cuối cùng (`DEFERRED`, không phải PASS). Test route, Python và JavaScript chỉ xác nhận phần tương ứng, chưa xác nhận thao tác người dùng trên browser.

| Trang | Operation đã nối với control | Browser |
|---|---|---|
| `/inventory` | `inventory.list_suppliers`, `save_supplier`, `create_receipt`, `list_receipts`, `receipt_detail`, `list_stock`, `update_threshold`, `low_stock` | DEFERRED |
| `/sales`, `/orders` | `sales.create_draft`, `add_line`, `update_line`, `delete_line`, `update_order`, `confirm_order`, `pay_order`, `list_orders`, `order_detail`, `change_status` | DEFERRED |
| `/`, `/analytics` | `analytics.dashboard`, `revenue`, `top_products`, `inventory_flow` | DEFERRED |

Trang `/employees` và `/products` đã có form nghiệp vụ, layout chung và helper API. Route/template tests cùng backend suite đã chạy; thao tác browser với dữ liệu thật vẫn cần nghiệm thu trước khi gắn nhãn `M4A_FRONTEND_CATALOG_HR_READY`. Không thay đổi backend, Registry, migration hoặc SQL.

Checkpoint sửa finding: khóa gốc phân công được giữ trong payload, selection công thức bị xóa khi đổi/bỏ sản phẩm, công thức được đọc lại sau lưu, mutation bị khóa khi chưa ready, hồ sơ nhân viên hiển thị đầy đủ và lỗi SQL được hiển thị theo thông điệp API. Browser automation báo `browser access host is unavailable`; 16 operation dưới đây vẫn **NOT_RUN trên browser**. Test route và backend không thay thế nghiệm thu giao diện.

Checklist nghiệm thu thủ công trên PostgreSQL 17 thử nghiệm sau migration 001–004: mở `/employees`, tạo chi nhánh kèm manager rồi sửa; tạo/sửa/xem nhân viên, cấp và thu hồi SELL/NHAP_HANG, xem cây; tạo/sửa/lọc ca và kiểm khóa employee_id/assignment_no. Mở `/products`, tạo/sửa/lọc đồ uống và topping, tạo/sửa nguyên liệu, lưu và đọc lại công thức nhiều dòng; đổi nhanh sản phẩm trong khi tải. Thử input sai, lỗi nghiệp vụ, gửi lặp, nullable/partial update và decimal. Cuối cùng kiểm Preview Mode, database unavailable, console JavaScript, `/sql-status` và các route cũ. Với mỗi thao tác, đọc lại dữ liệu qua UI và PostgreSQL trước khi đánh dấu PASS.

| Operation | Trang / control | Kịch bản cần xác minh trên browser |
|---|---|---|
| hr.list_branches | employees / danh sách chi nhánh | Tải, lọc, tìm kiếm |
| hr.save_branch | employees / form chi nhánh | Tạo cùng manager, đổi manager |
| hr.list_employees | employees / danh sách nhân viên | Lọc chi nhánh, tìm kiếm |
| hr.employee_detail | employees / Chi tiết | Đọc hồ sơ và cấp trên |
| hr.save_employee | employees / form nhân viên | Tạo, cập nhật từng phần |
| hr.management_tree | employees / Cây quản lý | Depth và path |
| hr.list_permissions | employees / Chi tiết | Đọc tập quyền |
| hr.save_permissions | employees / Lưu quyền | Thay toàn bộ tập quyền |
| hr.list_assignments | employees / Phân công | Lọc ngày, chi nhánh, nhân viên |
| hr.save_assignment | employees / form phân công | Tạo, cập nhật ca |
| inventory.list_products | products / danh sách sản phẩm | Lọc trạng thái, loại, tên |
| inventory.save_product | products / form sản phẩm | Tạo, cập nhật từng phần |
| inventory.product_detail | products / Công thức | Xem dòng nguyên liệu |
| inventory.list_ingredients | products / danh sách nguyên liệu | Tải danh sách |
| inventory.save_ingredient | products / form nguyên liệu | Tạo, cập nhật |
| inventory.save_recipe | products / form công thức | Lưu nhiều dòng một request |

## Kết quả M3B

- Decimal PostgreSQL được giải mã thành `Decimal` và trả dưới dạng JSON string chính xác, kể cả các trường contract decimal trong JSONB lồng nhau. Regression `10000999999999899.99` không còn lệch `+0.01`.
- `/ready` kiểm tra kết nối, 13 bảng, history/checksum migration 004, 30 function đúng chữ ký, 10 view, trigger công thức đang bật trên `dong_don` và 2 sequence trong đúng schema.
- `sales.update_line` giữ sáu trường output đã duyệt; note được xác nhận qua `sales.order_detail`.
- Registry source kích hoạt đúng 38 operation; default của operation mới vẫn `PENDING`.
- Verification PostgreSQL 17/Docker cách ly: acceptance M3B `10 passed, 1 warning`; migration safety `14 passed`; full suite `82 passed, 1 warning` (tăng 6 test từ baseline M3A 76); Ruff và `git diff --check` PASS. Docker runtime: image build, migration replay, `/health`, `/ready`, frontend và operation HR/Inventory đại diện PASS.

## Baseline và phạm vi M1

- Foundation đã hoàn thành trên `main` tại `4b9aff3790285ab847c8c48a8d01289e3180a00d`.
- Nhánh `integration/sql-modules` tập hợp snapshot đã review: HR & Analytics `82770480b3305d136a94f36f512f88c024f23a7f`, Inventory `db175f6c4997a85707f5c65cd87ceb09fae1dbc5`, Sales `43ea897cd2ac3397aa44d003ed7dc05f067a3054`.
- SQL contract của ba module đã được hợp nhất theo các quyết định được duyệt đến ngày 02/12/2026.
- DDL trong `hr_objects.sql`, `inventory_objects.sql`, `sales_objects.sql` đã được tập hợp vào migration `004_install_business_objects.sql`. Chưa bật operation runtime và toàn bộ 38 operation trong Registry vẫn `PENDING` đến M3.

## Bằng chứng migration M2

- Thứ tự chính thức: preflight → HR & Analytics → Inventory → Sales → đồng bộ sequence → smoke test, trong một transaction của runner.
- Preflight khóa bảng dữ liệu liên quan, từ chối object collision trong đúng schema đích và từ chối tất cả dòng bán lịch sử thiếu công thức.
- Sequence chỉ được tạo trong 004 và khởi tạo bằng `ALTER SEQUENCE ... RESTART WITH`; mã không đúng định dạng bị bỏ qua, mã hợp lệ lớn nhất quyết định giá trị tiếp theo, trường hợp cạn miền dừng an toàn.
- Rehearsal PostgreSQL 17 bao phủ fresh install, upgrade foundation, dữ liệu hợp lệ, thiếu công thức, bốn nhóm collision, lỗi giữa migration, replay và hai giới hạn sequence. Fault injection dùng bản sao migration test, không sửa migration production.
- Lỗi preflight/fault injection rollback toàn bộ 004, không ghi migration history, không để lại object dở và bảo toàn dữ liệu foundation/lịch sử.
- Database thật chỉ được chạy khi có backup đã kiểm tra, quyền triển khai riêng và cửa sổ bảo trì không có tiến trình nghiệp vụ ghi dữ liệu. Checkpoint này không xác nhận database chính đã được nâng cấp.

## Bằng chứng nghiệm thu API M3A

`tests/test_business_api_acceptance.py` dùng migration runner 001–004 trong schema/database PostgreSQL 17 cách ly, bật 38 operation chỉ trong bộ nhớ và gọi endpoint FastAPI thật. Không cài lại `*_objects.sql`, không mock `SqlExecutor`, kết quả operation hoặc dependency nghiệp vụ.

- Focused M3A: 4 passed, 1 warning. Full suite: 76 passed, 1 warning, tăng 4 test từ baseline M2 là 72; không skip. Ruff và `git diff --check` PASS.
- 38/38 operation được gọi thành công qua FastAPI → Registry → validation → SqlExecutor → PostgreSQL, có assertion nghiệp vụ; Registry source vẫn `PENDING`.
- HR tạo branch/manager, partial update employee, quyền và ca động theo `Asia/Ho_Chi_Minh`; Inventory dùng quyền HR thật; Sales dùng trigger/công thức và hàm tính tiền thật; Analytics đối chiếu cùng dữ liệu.
- Tồn không tiêu hao trước `HOAN_TAT`; sau hoàn tất: NL1 nhận 100, tiêu hao 1.500, còn 98.500; NL2 nhận 50, tiêu hao 0.666. Doanh thu sau giảm là 14.20.
- Error/transaction evidence: nhập hàng thiếu quyền và xóa món cha còn topping trả `BUSINESS_RULE_VIOLATION`, dữ liệu trước đó không bị thay đổi; GET write=405, unknown=404, invalid=422, Preview SQL=501.

### Coverage 38 operation qua backend

Mọi dòng dưới đây dùng migration 004, API thật và assertion trong `test_all_38_business_operations_through_real_backend`; trạng thái đều PASS ở mức thực thi/nghiệp vụ.

| Operation | Dependency | Assertion chính |
|---|---|---|
| `hr.save_branch` | N/A | Branch và manager cùng transaction |
| `hr.list_branches` | N/A | Lọc trạng thái, manager đúng |
| `hr.save_employee` | HR | Tạo và partial update giữ trường cũ |
| `hr.list_employees` | HR | Lọc đúng branch |
| `hr.employee_detail` | HR | Trả tập quyền thật |
| `hr.management_tree` | HR | Depth 0/1, `text[]` path |
| `hr.save_permissions` | HR | Cấp SELL, NHAP_HANG |
| `hr.list_permissions` | HR | Đúng hai quyền |
| `hr.save_assignment` | HR | Tạo và cập nhật ca |
| `hr.list_assignments` | HR | Lọc employee/branch/ngày |
| `inventory.save_product` | N/A | Tạo và partial update |
| `inventory.list_products` | N/A | Lọc DANG_BAN |
| `inventory.product_detail` | Inventory | Công thức 3 chữ số thập phân |
| `inventory.save_ingredient` | N/A | Tạo và partial update |
| `inventory.list_ingredients` | N/A | Lọc DANG_DUNG |
| `inventory.save_recipe` | Inventory | Món chính, topping, món xóa |
| `inventory.save_supplier` | N/A | Tạo, nullable email update |
| `inventory.list_suppliers` | N/A | Lọc HOP_TAC |
| `inventory.create_receipt` | HR thật | Từ chối NV2, chấp nhận NV1 |
| `inventory.list_receipts` | HR thật | Lọc branch/ngày |
| `inventory.receipt_detail` | Inventory | Header và 2 lines lồng nhau |
| `inventory.list_stock` | Sales thật | Nhập/tiêu hao/tồn trước-sau |
| `inventory.update_threshold` | Inventory | Ngưỡng 99.000 |
| `inventory.low_stock` | Sales thật | Chỉ NL1 dưới ngưỡng |
| `sales.create_draft` | HR thật | Mã đơn, số phục vụ, quyền/ca |
| `sales.add_line` | Inventory thật | Món chính, topping, trigger công thức |
| `sales.update_line` | Sales | Quantity giữ 1, note được lưu |
| `sales.delete_line` | Sales | Từ chối cha có topping, xóa dòng độc lập |
| `sales.update_order` | Sales | Kênh, customer, giảm 5.25, phải trả 14.20 |
| `sales.list_orders` | Sales | Lọc branch/ngày/NHAP |
| `sales.order_detail` | Sales/Inventory | 2 lines, note, giá chốt, tổng tiền |
| `sales.confirm_order` | HR/Inventory thật | DA_XAC_NHAN và chốt giá |
| `sales.pay_order` | Sales thật | TIEN_MAT, phải trả 14.20 |
| `sales.change_status` | HR thật | DANG_CHE_BIEN → HOAN_TAT |
| `analytics.dashboard` | Sales/Inventory thật | Revenue, count, top TP1, low-stock count |
| `analytics.revenue` | Sales thật | day/branch/channel đều 14.20 |
| `analytics.top_products` | Sales thật | TP1 rank 1, SP1 rank 2, tiền trước giảm |
| `analytics.inventory_flow` | Inventory/Sales thật | Nhập, tiêu hao, còn, đơn vị khớp |

### Findings M3A và kết quả M3B

1. **M3A-F01 — RESOLVED:** response decimal dùng JSON string chính xác; regression giá trị lớn và JSONB lồng nhau PASS.
2. **M3A-F02 — RESOLVED:** `/ready` kiểm tra migration/checksum 004 và đủ 43 object trong đúng schema.
3. **M3A-F03 — RESOLVED:** giữ sáu trường output của `sales.update_line`; note đọc lại qua `sales.order_detail`.

## Bằng chứng kiểm thử M1

Môi trường: Python 3.12.16, uv 0.13.7, PostgreSQL 17 trong container thử nghiệm riêng dùng `tmpfs`; source hiện tại được bind vào container. Foundation 001–003 được áp dụng từ đầu trước khi chạy test.

| Kiểm tra | Kết quả |
|---|---|
| `uv sync --locked --extra dev` | PASS; 36 package resolved từ `uv.lock` |
| `python scripts/migrate.py` | PASS; áp dụng 001, 002, 003, 004 |
| `pytest -q tests/test_business_migration.py` | PASS; 14 passed |
| `pytest -q tests/test_inventory.py::test_inventory_sales_hr_end_to_end` | PASS; 1 passed, 1 warning |
| `pytest -q` | PASS; 72 passed, 1 warning |
| `ruff check .` | PASS |
| `git diff --check` | PASS sau khi bỏ một dòng trắng EOF cơ học trong `tests/test_api.py` |

Warning duy nhất là deprecation của alias `anyio.abc.BlockingPortal` trong Starlette TestClient. M2 tăng từ 58 lên 72 test do bổ sung 14 test migration/parity; không có skip.

Checksum SHA-256 của foundation giữ nguyên:

| Migration | SHA-256 |
|---|---|
| `001_create_tables.sql` | `87a25b4b7e599b97ff8287cbb9a8fd3bd8b03fd2f69183413c326f68f5e22d2e` |
| `002_base_constraints.sql` | `f4c21fb71e981af80362c87d950290b30cb790ddd735fcf9d385cf88586b835a` |
| `003_review_schema_alignment.sql` | `adfa9d39263619c259e5ac3aca9cd0f651eb841a5eca86a2bff5137c6f99aae2` |
| `004_install_business_objects.sql` | `842e725b89b29f2e310aaf6404e3dbef484ee5b26293d947f9aedc69a433db2e` |

## Coverage M1 trước migration 004 (lịch sử)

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

## Khảo sát DDL trước M2 (lịch sử)

- HR & Analytics: 4 view, 8 function; cung cấp `fn_check_employee_permission`, đọc `fn_calculate_order_totals` khi thực thi Analytics.
- Inventory: 6 view, 11 function, 1 trigger và 1 sequence; cung cấp `fn_calculate_inventory`, gọi `fn_check_employee_permission` khi tạo phiếu và đọc Sales tables khi tính tiêu hao.
- Sales: 11 function và 1 sequence; cung cấp `fn_calculate_order_totals`, gọi `fn_check_employee_permission`, và chịu trigger công thức của Inventory khi ghi dòng bán.
- Không có procedure/index mới trong ba file. Tên object nội bộ có prefix module; ba tên dùng chung được giữ nguyên theo contract. Rủi ro collision của DDL nguồn đã được giải quyết bằng preflight trong migration 004.

Thứ tự được duyệt và hiện thực trong 004 là **HR & Analytics → Inventory → Sales**. HR cung cấp kiểm quyền mà hai module ghi cần khi thực thi; Inventory cài trigger công thức trước Sales; Analytics chỉ được sử dụng sau khi cả ba nhóm object đã cài và smoke-test thành công.

Danh sách dưới đây ghi lại rủi ro **trước khi có migration 004**; preflight, sequence và rollback đã được xử lý, kiểm thử tại M2 như phần bằng chứng phía trên:

1. Database trống: ba DDL đã được suite cài thành công cùng foundation trong schema cô lập. Cần thêm rehearsal đúng thứ tự migration được leader chọn, không dùng fixture/stub.
2. Database có dữ liệu: kiểm tra collision trong `pg_proc`, `pg_views`, `pg_trigger`, `pg_class`; chạy toàn bộ DDL nguyên tử và không dùng `CASCADE` để xử lý collision.
3. `seq_sales_order_id` bắt đầu từ 1 và `fn_sales_create_draft` không retry khi mã `D` đã tồn tại: cần preflight mã đơn hiện có và phương án `setval`/khởi tạo sequence được leader duyệt.
4. `seq_inventory_receipt` cũng bắt đầu từ 1 nhưng function retry bằng `ON CONFLICT`; dữ liệu lịch sử lớn có thể gây nhiều vòng lặp. Cần preflight mã `PN` và cân nhắc đồng bộ sequence để tránh chi phí/rủi ro cạn sequence.
5. Trigger Inventory chỉ chặn insert/update mới. Dòng bán lịch sử thiếu công thức vẫn tồn tại và làm tiêu hao bị thiếu; cần truy vấn đối chiếu `dong_don` với `cong_thuc`, báo cáo số lượng và xin quyết định D2 về remediation trước khi bật báo cáo.
6. Rollback: chạy DDL trong một transaction trên bản sao dữ liệu đại diện; cố ý gây lỗi giữa migration để xác nhận không còn object/dấu vết checksum; backup/restore rehearsal trước mọi database có dữ liệu. Không hạ migration bằng `DROP ... CASCADE` tự động.

## Việc còn lại trước nghiệm thu và triển khai database chính

- Nghiệm thu giao diện trực tiếp bởi leader vẫn DEFERRED; frontend đã có control cho 38 operation.
- B01 và B08 đã được leader duyệt và triển khai/document hóa ở checkpoint migration 005; bản sao database triển khai phải qua preflight trước khi áp dụng.
- Thực hiện backup/rehearsal trên bản sao dữ liệu triển khai và xử lý mọi preflight blocker qua phê duyệt riêng trước khi chạy database thật.
- Database chính chưa được áp dụng migration 004–005; checkpoint này chỉ xác nhận trên môi trường PostgreSQL cách ly.
# M5A — MVP frontend correctness (2026-12-06)

- MVP-F01: form tạo đơn nháp hiện thông tin khách khi chọn giao hàng, kiểm tra giá trị sau trim, gửi payload rõ ràng và đọc lại đơn qua API. Hai kênh còn lại gửi `customer: null`.
- MVP-F02: editor giữ `orderId` và `lineNo` tại lúc mở; đổi đơn hoặc đóng editor xóa state; submit từ chối editor không còn hợp lệ. Mutation dùng định danh đã giữ và chỉ đọc lại chi tiết nếu đơn đó vẫn được chọn.
- MVP-F03: phiếu nhập hiển thị giờ Việt Nam, tạo mặc định bằng `Asia/Ho_Chi_Minh` và gửi thời gian với offset `+07:00`.
- File: `app/templates/workflow.html`, `app/static/js/workflow.js`, `tests/workflow_frontend.test.cjs`, tài liệu này.
- Kiểm thử JavaScript: `node --test tests/workflow_frontend.test.cjs` — 4/4 pass; `node --check` cho ba file JavaScript và `git diff --check` pass. Kiểm tra hai mã đơn A/B bằng test editor và payload mutation.
- Đây là checkpoint chờ CI, chưa phải nghiệm thu M5A. Browser thật và PostgreSQL cách ly: NOT_RUN. `uv run --locked pytest -q` và `uv run --locked ruff check .` chưa chạy thành công vì Application Control chặn interpreter `.venv`; Docker CLI có nhưng daemon không chạy, nên `/ready` thử nghiệm cũng NOT_RUN. Push checkpoint được AI Architect cho phép để lấy bằng chứng CI; kết quả CI cần ghi nhận sau push.

## M5B — nghiệm thu SQL trên CI cách ly (2026-12-06)

Xem [báo cáo nghiệm thu](MVP_ACCEPTANCE.md). CI PostgreSQL 17 áp dụng migration 001–005, seed hai lần, chạy 100 pytest, 4 Node test, Ruff và script đối chiếu SQL/EXPLAIN thành công tại [run 47665890400](https://github.com/theanh-28/food-beverage-chain-management/actions/runs/47665890400). Browser acceptance vẫn NOT_RUN; không tác động database chính hoặc baseline SQL frozen.

## M5C — chuẩn bị bàn giao MVP (2026-12-06)

Đối chiếu tồn kho theo nguyên liệu/đơn vị và cảnh báo ngưỡng mặc định 0 đã PASS tại [CI run 47667724487](https://github.com/theanh-28/food-beverage-chain-management/actions/runs/47667724487). README và HANDOFF hiện hướng dẫn chạy từ branch `integration/sql-modules`, chuẩn bị ca demo đúng ngày và phân biệt checkpoint lịch sử. [Browser smoke CI run 47668238270](https://github.com/theanh-28/food-beverage-chain-management/actions/runs/47668238270) PASS trên PostgreSQL riêng; xem [MVP_ACCEPTANCE.md](MVP_ACCEPTANCE.md) để biết phạm vi và giới hạn. Không đổi SQL frozen hoặc database chính.

## M6 — MVP_ACCEPTED / MAIN_MERGED (2026-12-06)

AI Architect đã review và merge [PR #10](https://github.com/theanh-28/food-beverage-chain-management/pull/10) vào `main` tại `bb45ba599ac717d2dbb6291b182336e5bee8f357`. [CI của main](https://github.com/theanh-28/food-beverage-chain-management/actions/runs/47669413562) PASS: migration 001–005, Ruff, pytest 100 pass/1 warning, Node 4/4, SQL acceptance và browser smoke trên PostgreSQL 17 cách ly. Trạng thái hiện hành là **MVP_ACCEPTED** và **MAIN_MERGED**; **DATABASE_MVP_FROZEN** tiếp tục được bảo toàn. Browser smoke chỉ bao phủ luồng demo đã ghi trong [MVP_ACCEPTANCE.md](MVP_ACCEPTANCE.md); database chính chưa được triển khai/nâng cấp. Issue #5 vẫn mở để AI Architect quyết định bước cuối.
