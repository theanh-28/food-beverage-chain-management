# Yêu cầu và quy tắc nghiệp vụ

Nguồn yêu cầu là `nhom_11.pdf`. Foundation thực thi PK/FK/UNIQUE/NOT NULL/CHECK một dòng, FK vòng deferred, FK ghép topping, miền số/trạng thái và tính duy nhất số phục vụ. SQL nghiệp vụ đã cài qua migration 004; 38 operation đã `IMPLEMENTED`. Migration 005 bổ sung CHECK B01 theo quyết định cuối của leader.

| Nhóm | Yêu cầu | Trạng thái foundation / module |
|---|---|---|
| R1-R4 | Chi nhánh-người phụ trách, nhân viên, cấp trên, phân công | Cấu trúc/FK có sẵn; HR triển khai B02-B04. |
| R5 | Sản phẩm, kích cỡ, loại, giá | Cột/CHECK giá có sẵn; Inventory quản lý lịch sử. |
| R6-R10 | Đơn, topping, giảm giá, thanh toán, giá chốt | Cấu trúc/FK ghép có sẵn; Sales triển khai B06-B11. |
| R11-R14 | Nguyên liệu, công thức, NCC, phiếu nhập | Cấu trúc/PK ghép có sẵn; Inventory triển khai B02,B05,B07,B12-B13. |
| R15 | Tồn suy diễn, cảnh báo, doanh thu | Không lưu tổng/tồn; Inventory và HR & Analytics triển khai query/view. |

## B01-B13

- **B01:** mã định danh duy nhất; PK/UNIQUE foundation và CHECK chống mã `''` hoặc toàn whitespace từ migration 005.
- **B02:** quyền, phân công, branch đúng thời điểm cho bán/nhập - HR cung cấp, Sales/Inventory gọi.
- **B03:** không tự quản lý/chu trình - HR.
- **B04:** giờ ca hợp lệ, không chồng - CHECK cơ bản đã có, HR kiểm tra overlap.
- **B05:** miền số - CHECK foundation; module kiểm tra object JSON và ngữ cảnh.
- **B06-B07:** món chính/topping, chốt giá/tính tiền/tiêu hao - Sales/Inventory.
- **B08-B11:** giảm giá, khách giao hàng, thanh toán/trạng thái/bảo toàn - Sales.
- **B12:** một nguyên liệu một lần trong phiếu - PK có sẵn, Inventory kiểm tra phiếu có dòng.
- **B13:** nhân viên tự kiểm khả năng phục vụ; tồn hỗ trợ theo dõi, công thức lịch sử - Inventory/Sales.

## Đối chiếu R1–R15 và B01–B13 với triển khai

Tên test là bằng chứng cho phạm vi được kiểm tra, không thay thế nghiệm thu giao diện. Tên vật lý của function/trigger được xác định trong ba file `*_objects.sql` và migration 004.

| Quy tắc | Bảng, constraint, function hoặc trigger | Test đối chiếu |
|---|---|---|
| R1 Chi nhánh, người phụ trách | `chi_nhanh`, `nhan_vien`, `fk_cn_phu_trach`, `fn_hr_save_branch` | `test_branch_creation_commits_as_one_api_operation` |
| R2 Nhân viên, quyền | `nhan_vien`, `nhan_vien_quyen`, `fn_hr_save_employee`, `fn_hr_save_permissions` | `test_manager_and_partial_updates`, `test_assignment_and_permission` |
| R3 Cấp trên, cây quản lý | `fk_nv_cap_tren`, `ck_khong_tu_quan_ly`, `fn_hr_save_employee`, `hr.management_tree` | `test_manager_and_partial_updates`, `test_all_38_business_operations_through_real_backend` |
| R4 Phân công | `phan_cong`, `ck_gio_phan_cong`, `fn_hr_save_assignment` | `test_assignment_and_permission`, `test_concurrent_assignments` |
| R5 Sản phẩm, giá | `san_pham`, `ck_loai_sp`, `ck_sp_status`, CHECK `gia_ban`, `fn_inventory_save_product` | `test_catalog`, `test_numeric_check_rejects_negative_price` |
| R6 Đơn, kênh bán | `don_hang`, `ck_kenh_ban`, `uq_don_hang_phuc_vu_ngay`, `fn_sales_create_draft` | `test_sales_happy_path_and_order_totals` |
| R7 Dòng đơn, topping | `dong_don`, FK ghép dòng cha, `fn_sales_add_line`, `fn_sales_update_line`, `fn_sales_delete_line` | `test_sales_validation_rules_and_price_snapshot` |
| R8 Giảm giá | `don_hang.loai_giam/gia_tri_giam`, `fn_calculate_order_totals` | `test_sales_happy_path_and_order_totals` |
| R9 Thanh toán | `don_hang.trang_thai_tt/phuong_thuc_tt`, `fn_sales_pay_order` | `test_sales_payment_method_contract`, `test_sales_payment_lock_with_two_connections` |
| R10 Xác nhận, chuyển trạng thái | `don_hang.trang_thai_don`, `fn_sales_confirm_order`, `fn_sales_change_status` | `test_sales_cancellation_policy`, `test_sales_transition_timestamps_are_taken_after_row_lock` |
| R11 Nguyên liệu | `nguyen_lieu`, `ck_nl_status`, `fn_inventory_save_ingredient` | `test_catalog` |
| R12 Công thức | `cong_thuc` PK `(ma_sp,ma_nl)`, `fn_inventory_save_recipe`, `trg_inventory_require_recipe` trên `dong_don` | `test_first_sale_and_recipe_lock` |
| R13 Nhà cung cấp | `nha_cung_cap`, `ck_ncc_status`, `fn_inventory_save_supplier` | `test_catalog`, `test_receipts_and_stock` |
| R14 Phiếu nhập | `phieu_nhap`, `chi_tiet_nhap` PK `(so_phieu,ma_nl)`, `fn_inventory_create_receipt` | `test_receipts_and_stock`, `test_input_limits_and_receipt_rollback` |
| R15 Tồn, cảnh báo, báo cáo | `ton` lưu ngưỡng; `fn_calculate_inventory`, `inventory.low_stock`, `analytics.dashboard/revenue/top_products` | `test_inventory_sales_hr_end_to_end`, `test_all_38_business_operations_through_real_backend` |
| B01 Mã không rỗng, duy nhất | PK/UNIQUE và 8 CHECK `ck_*_nonempty` trên mã gốc/mã quyền | `test_005_upgrade_preserves_data_and_installs_all_checks`, `test_005_rejects_empty_and_whitespace_identifiers` |
| B02 Quyền/ca đúng thời điểm | `nhan_vien_quyen`, `phan_cong`, `fn_check_employee_permission` được Sales/Inventory gọi | `test_inventory_receiving_permission_at_assigned_branch_and_shift` |
| B03 Không tự quản lý/chu trình | `ck_khong_tu_quan_ly`, `fk_nv_cap_tren`, `fn_hr_save_employee` | `test_manager_and_partial_updates` |
| B04 Giờ ca, không chồng | `ck_gio_phan_cong`, `fn_hr_save_assignment` | `test_assignment_and_permission`, `test_concurrent_assignments` |
| B05 Miền số | CHECK và `numeric(14,2)/(14,3)` ở foundation; validators SQL module | `test_numeric_check_rejects_negative_price`, `test_input_limits_and_receipt_rollback`, `test_invalid_hr_payload_preserves_saved_data` |
| B06 Món chính/topping | `dong_don` FK ghép, `fn_sales_add_line`, `fn_sales_confirm_order` | `test_sales_validation_rules_and_price_snapshot` |
| B07 Giá chốt, tiêu hao | `dong_don.don_gia_chot`, `fn_calculate_order_totals`, `fn_calculate_inventory` | `test_history_and_configured_threshold`, `test_inventory_sales_hr_end_to_end` |
| B08 Giảm giá | `fn_calculate_order_totals`: phần trăm dùng `round(tiền_hàng × tỷ_lệ / 100, 2)` | `test_sales_happy_path_and_order_totals`; quy tắc báo cáo đã thống nhất |
| B09 Khách giao hàng | `fn_sales_create_draft`, `fn_sales_update_order` | `test_sales_validation_rules_and_price_snapshot` |
| B10 Thanh toán/trạng thái | `fn_sales_pay_order`, `fn_sales_change_status` | `test_sales_payment_method_contract`, `test_sales_cancellation_policy` |
| B11 Bảo toàn sau thanh toán | Khóa dòng `don_hang`, các hàm mutation Sales | `test_sales_payment_lock_with_two_connections`, `test_sales_validation_rules_and_price_snapshot` |
| B12 Một nguyên liệu/phiếu | `chi_tiet_nhap` PK `(so_phieu,ma_nl)`, `fn_inventory_create_receipt` | `test_receipts_and_stock`, `test_input_limits_and_receipt_rollback` |
| B13 Tồn và công thức lịch sử | `fn_inventory_save_recipe`, `trg_inventory_require_recipe`, `fn_calculate_inventory` | `test_first_sale_and_recipe_lock`, `test_negative_stock_without_configured_threshold` |

## Điểm cần thống nhất cho báo cáo

- **B01 — đã duyệt và triển khai:** migration `005_nonempty_identifiers.sql` kiểm tra dữ liệu cũ rồi thêm CHECK có tên cho mã gốc `chi_nhanh.ma_cn`, `nhan_vien.ma_nv`, `nha_cung_cap.ma_ncc`, `nguyen_lieu.ma_nl`, `san_pham.ma_sp`, `phieu_nhap.so_phieu`, `don_hang.ma_don` và mã quyền `nhan_vien_quyen.quyen_thao_tac`. Mỗi mã phải có ít nhất một ký tự không phải whitespace; biểu thức gồm lớp `[[:space:]]` và các mã Unicode U+0085, U+00A0, U+2007, U+202F mà locale PostgreSQL thử nghiệm không nhận vào lớp này. Dữ liệu vi phạm làm migration dừng và rollback, không tự sửa. FK ở bảng con tiếp tục bảo vệ tham chiếu. Không áp đặt tiền tố hay định dạng mới.
- **B08 — đã thống nhất:** tiền giảm phần trăm làm tròn đến **hai chữ số thập phân** (`round(..., 2)`) theo SQL hiện tại. Ví dụ `14.20 × 5.25%` cho `0.75`. Báo cáo môn học dùng cách diễn đạt này; không đổi thuật toán.
- **R12:** Có thể tạo bản ghi danh mục `san_pham` trước công thức. `trg_inventory_require_recipe` từ chối INSERT/đổi `ma_sp` vào `dong_don` nếu sản phẩm chưa có ít nhất một dòng `cong_thuc`. Công thức được thay nguyên tử trước lần bán đầu; đã có dòng bán thì không thay công thức cũ.
- **R14:** Thành tiền và tổng phiếu là giá trị suy diễn, không có cột lưu. Truy vấn minh họa ở `DATABASE_SPEC.md`.
- **DB-05 — migration 008 đang review:** `fn_sales_confirm_order` khóa các sản phẩm của đơn theo mã và kiểm lại `DANG_BAN` trước khi chốt giá. Món chính hoặc topping đã ngừng bán làm toàn bộ lần xác nhận thất bại; đơn đã xác nhận trước đó không bị hồi tố.
- **DB-09 — truy vấn runtime đang review:** `inventory.receipt_detail` nhân số lượng với đơn giá bằng `numeric` và cộng thành tổng phiếu khi đọc. Không lưu thành tiền hoặc làm tròn về hai chữ số thập phân.
- **Giới hạn đồng thời:** DB-05 bảo vệ trạng thái/giá sản phẩm trong lúc xác nhận; đồng bộ quyền và phân công giữa HR, Sales và Inventory (DB-10) vẫn chưa được giải quyết toàn diện.

## Phân tầng thực thi (Enforcement Layering — Phase 2)

Không phải mọi quy tắc nghiệp vụ đều được bảo vệ khi ghi DML trực tiếp lên bảng; hệ thống phân tầng kiểm soát theo phạm vi như sau:

| Lớp thực thi | Quy tắc | Cơ chế | Phạm vi bảo vệ | Test chứng minh |
| --- | --- | --- | --- | --- |
| CHECK miền giá trị lưu trữ | B01 (8 mã), F02 (15 cột text), B05/F01 (2 CHECK giảm giá `don_hang`) | `CHECK` trong `005` và `007` | Mọi lệnh `INSERT`/`UPDATE` trực tiếp trên bảng và qua operation | `test_f01_*`, `test_f02_*` |
| Validation trước coercion | B05 (lương âm, giảm giá >100 / `KHONG_GIAM` ≠ 0) | Kiểm tra JSON/tham số gốc trong `006` (`fn_hr_save_employee`, `fn_sales_update_order`) | Qua function SQL trước khi ép về `numeric(14,2)` | `test_numeric_domain_migration.py` |
| Quy tắc liên bảng & chuyển trạng thái | B02, B03, B04, B06–B13, F03 (mốc ngày `work_date >= start_date`, `work_date >= opened_on`) | Function PL/pgSQL/SQL & trigger (`004`, `007`) | Qua operation/function nghiệp vụ (không phải constraint liên bảng toàn cục khi DML trực tiếp) | `test_f03_*`, `test_sales_sql.py`, `test_inventory.py`, `test_hr_analytics.py` |
| API validation khoảng ngày | F04 (`sales.list_orders`, `inventory.list_receipts`, 4 operation `analytics.*`) | Kiểm tra `date_from > date_to` trong `app/api/operations.py` (HTTP 422 `INVALID_PARAMETERS`) | Qua HTTP API / `run_registered_operation` | `test_f04_api_*` |
| SQL validation khoảng ngày | F04 (`fn_hr_revenue`, `fn_hr_top_products`, `fn_calculate_inventory`) | `RAISE EXCEPTION` ở đầu function PL/pgSQL (`007`), bảo vệ cả `analytics.dashboard` | Mọi lời gọi SQL trực tiếp kể cả khi DB trống | `test_f04_sql_*` |
