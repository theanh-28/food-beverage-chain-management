# Nghiệm thu SQL và MVP — M5B

## Baseline và môi trường

- Baseline đã review: `0dfeaeefffd6167a8b457c0d349e78e289eed3a9` trên `integration/sql-modules`.
- Framework local: Personal Engineering Framework 2.0.0, revision `a9e8b1b3293fdf8b50f9ad68dd4cbc44a0a7aadf`.
- CI: Ubuntu, Python 3.12 từ `uv.lock`, PostgreSQL 17 service. Script nghiệm thu tạo schema riêng có tên ngẫu nhiên và xóa sau khi chạy; không dùng database chính/demo.
- Bằng chứng đối chiếu theo nguyên liệu và đơn vị: [CI revision `b785097`](https://github.com/theanh-28/food-beverage-chain-management/actions/runs/47667724487), kết luận success. Số đo EXPLAIN ở bảng dưới lấy từ [CI revision `3692ce4`](https://github.com/theanh-28/food-beverage-chain-management/actions/runs/47665890400); đây là một lần đo cụ thể, không phải benchmark tải.

## Ma trận R1–R15 và B01–B13

Ma trận sau đối chiếu vật thể SQL và test thực tế theo `docs/BUSINESS_RULES.md`. PASS chỉ xác nhận test hiện hành trên PostgreSQL CI; thao tác browser và tải production không nằm trong trạng thái này. Các mục liên quan dữ liệu mẫu được đối chiếu thêm ở phần dưới.

| Quy tắc | Bảng, constraint, function hoặc trigger | Test đối chiếu | Trạng thái | Khoảng trống |
| --- | --- | --- | --- | --- |
| R1 Chi nhánh, người phụ trách | `chi_nhanh`, `nhan_vien`, `fk_cn_phu_trach`, `fn_hr_save_branch` | `test_branch_creation_commits_as_one_api_operation` | PASS (CI) | UI full NOT_RUN |
| R2 Nhân viên, quyền | `nhan_vien`, `nhan_vien_quyen`, `fn_hr_save_employee`, `fn_hr_save_permissions` | `test_manager_and_partial_updates`, `test_assignment_and_permission` | PASS (CI) | UI full NOT_RUN |
| R3 Cấp trên, cây quản lý | `fk_nv_cap_tren`, `ck_khong_tu_quan_ly`, `fn_hr_save_employee`, `hr.management_tree` | `test_manager_and_partial_updates`, `test_all_38_business_operations_through_real_backend` | PASS (CI) | UI full NOT_RUN |
| R4 Phân công | `phan_cong`, `ck_gio_phan_cong`, `fn_hr_save_assignment` | `test_assignment_and_permission`, `test_concurrent_assignments` | PASS (CI) | UI full NOT_RUN |
| R5 Sản phẩm, giá | `san_pham`, `ck_loai_sp`, `ck_sp_status`, CHECK `gia_ban`, `fn_inventory_save_product` | `test_catalog`, `test_numeric_check_rejects_negative_price` | PASS (CI) | UI full NOT_RUN |
| R6 Đơn, kênh bán | `don_hang`, `ck_kenh_ban`, `uq_don_hang_phuc_vu_ngay`, `fn_sales_create_draft` | `test_sales_happy_path_and_order_totals` | PASS (CI) | UI full NOT_RUN |
| R7 Dòng đơn, topping | `dong_don`, FK ghép dòng cha, `fn_sales_add_line`, `fn_sales_update_line`, `fn_sales_delete_line` | `test_sales_validation_rules_and_price_snapshot` | PASS (CI) | UI full NOT_RUN |
| R8 Giảm giá | `don_hang.loai_giam/gia_tri_giam`, `fn_calculate_order_totals` | `test_sales_happy_path_and_order_totals` | PASS (CI) | UI full NOT_RUN |
| R9 Thanh toán | `don_hang.trang_thai_tt/phuong_thuc_tt`, `fn_sales_pay_order` | `test_sales_payment_method_contract`, `test_sales_payment_lock_with_two_connections` | PASS (CI) | UI full NOT_RUN |
| R10 Xác nhận, chuyển trạng thái | `don_hang.trang_thai_don`, `fn_sales_confirm_order`, `fn_sales_change_status` | `test_sales_cancellation_policy`, `test_sales_transition_timestamps_are_taken_after_row_lock` | PASS (CI) | UI full NOT_RUN |
| R11 Nguyên liệu | `nguyen_lieu`, `ck_nl_status`, `fn_inventory_save_ingredient` | `test_catalog` | PASS (CI) | UI full NOT_RUN |
| R12 Công thức | `cong_thuc` PK `(ma_sp,ma_nl)`, `fn_inventory_save_recipe`, `trg_inventory_require_recipe` trên `dong_don` | `test_first_sale_and_recipe_lock` | PASS (CI) | UI full NOT_RUN |
| R13 Nhà cung cấp | `nha_cung_cap`, `ck_ncc_status`, `fn_inventory_save_supplier` | `test_catalog`, `test_receipts_and_stock` | PASS (CI) | UI full NOT_RUN |
| R14 Phiếu nhập | `phieu_nhap`, `chi_tiet_nhap` PK `(so_phieu,ma_nl)`, `fn_inventory_create_receipt` | `test_receipts_and_stock`, `test_input_limits_and_receipt_rollback` | PASS (CI) | UI full NOT_RUN |
| R15 Tồn, cảnh báo, báo cáo | `ton` lưu ngưỡng; `fn_calculate_inventory`, `inventory.low_stock`, `analytics.dashboard/revenue/top_products` | `test_inventory_sales_hr_end_to_end`, `test_all_38_business_operations_through_real_backend` | PASS (CI) | UI full NOT_RUN |
| B01 Mã không rỗng, duy nhất | PK/UNIQUE và 8 CHECK `ck_*_nonempty` trên mã gốc/mã quyền | `test_005_upgrade_preserves_data_and_installs_all_checks`, `test_005_rejects_empty_and_whitespace_identifiers` | PASS (CI) | UI full NOT_RUN |
| B02 Quyền/ca đúng thời điểm | `nhan_vien_quyen`, `phan_cong`, `fn_check_employee_permission` được Sales/Inventory gọi | `test_inventory_receiving_permission_at_assigned_branch_and_shift` | PASS (CI) | UI full NOT_RUN |
| B03 Không tự quản lý/chu trình | `ck_khong_tu_quan_ly`, `fk_nv_cap_tren`, `fn_hr_save_employee` | `test_manager_and_partial_updates` | PASS (CI) | UI full NOT_RUN |
| B04 Giờ ca, không chồng | `ck_gio_phan_cong`, `fn_hr_save_assignment` | `test_assignment_and_permission`, `test_concurrent_assignments` | PASS (CI) | UI full NOT_RUN |
| B05 Miền số | CHECK và `numeric(14,2)/(14,3)` ở foundation; validators SQL module | `test_numeric_check_rejects_negative_price`, `test_input_limits_and_receipt_rollback`, `test_invalid_hr_payload_preserves_saved_data` | PASS (CI) | UI full NOT_RUN |
| B06 Món chính/topping | `dong_don` FK ghép, `fn_sales_add_line`, `fn_sales_confirm_order` | `test_sales_validation_rules_and_price_snapshot` | PASS (CI) | UI full NOT_RUN |
| B07 Giá chốt, tiêu hao | `dong_don.don_gia_chot`, `fn_calculate_order_totals`, `fn_calculate_inventory` | `test_history_and_configured_threshold`, `test_inventory_sales_hr_end_to_end` | PASS (CI) | UI full NOT_RUN |
| B08 Giảm giá | `fn_calculate_order_totals`: phần trăm dùng `round(tiền_hàng × tỷ_lệ / 100, 2)` | `test_sales_happy_path_and_order_totals`; quy tắc báo cáo đã thống nhất | PASS (CI) | UI full NOT_RUN |
| B09 Khách giao hàng | `fn_sales_create_draft`, `fn_sales_update_order` | `test_sales_validation_rules_and_price_snapshot` | PASS (CI) | UI full NOT_RUN |
| B10 Thanh toán/trạng thái | `fn_sales_pay_order`, `fn_sales_change_status` | `test_sales_payment_method_contract`, `test_sales_cancellation_policy` | PASS (CI) | UI full NOT_RUN |
| B11 Bảo toàn sau thanh toán | Khóa dòng `don_hang`, các hàm mutation Sales | `test_sales_payment_lock_with_two_connections`, `test_sales_validation_rules_and_price_snapshot` | PASS (CI) | UI full NOT_RUN |
| B12 Một nguyên liệu/phiếu | `chi_tiet_nhap` PK `(so_phieu,ma_nl)`, `fn_inventory_create_receipt` | `test_receipts_and_stock`, `test_input_limits_and_receipt_rollback` | PASS (CI) | UI full NOT_RUN |
| B13 Tồn và công thức lịch sử | `fn_inventory_save_recipe`, `trg_inventory_require_recipe`, `fn_calculate_inventory` | `test_first_sale_and_recipe_lock`, `test_negative_stock_without_configured_threshold` | PASS (CI) | UI full NOT_RUN |

## Coverage 38 operation

Registry có 10 Sales, 14 Inventory, 10 HR và 4 Analytics operation, tổng **38/38 IMPLEMENTED**. `test_all_38_business_operations_through_real_backend` gọi đủ 38 operation qua backend thật; CI pytest **100 passed, 1 warning**. `/ready` trả `status=ready`, `business_table_count=13` trên schema nghiệm thu.

## Fresh install, seed và đối chiếu độc lập

- Migration 001–005 áp dụng trên schema trống; chạy lại giữ nguyên năm bản ghi history và checksum. Seed lần hai trên cùng schema không tạo trùng.
- Seed: **3** chi nhánh, **15** nhân viên, **20** sản phẩm, **15** nguyên liệu, **4** nhà cung cấp, **6** phiếu nhập, **60** đơn hàng.
- Truy vấn độc lập trên bảng `don_hang`/`dong_don`, dùng giá chốt và giảm giá, cho **30** đơn đã thanh toán và doanh thu **1.240.000,00**; khớp `analytics.dashboard`.
- Đối chiếu trực tiếp bảng nghiệp vụ với `inventory.list_stock` cho **45** cặp chi nhánh/nguyên liệu và `analytics.inventory_flow` theo từng cặp `(ingredient_id, unit)` cho **15** nguyên liệu. Nhập, tiêu hao từ đơn `HOAN_TAT` và tồn đều khớp; **3** cảnh báo khớp API Inventory và dashboard. Truy vấn cảnh báo dùng ngưỡng mặc định **0** khi không có bản ghi `ton`.

| Đơn vị | Nhập | Tiêu hao | Tồn cuối |
| --- | ---: | ---: | ---: |
| g | 3.120,000 | 42,000 | 3.078,000 |
| ml | 480,000 | 3,500 | 476,500 |

Ví dụ `NL_DEMO_01` (g): nhập 240,000, tiêu hao 3,000, tồn 237,000. `NL_DEMO_04` (ml): nhập 240,000, tiêu hao 1,750, tồn 238,250. Không cộng g và ml thành một đại lượng tồn chung.
- Dòng bán thiếu công thức: **0**; topping sai quan hệ: **0**; đơn có trạng thái/thanh toán bất nhất: **0**.
- Doanh thu theo ngày (**20 nhóm**), chi nhánh (**3 nhóm**), kênh bán (**3 nhóm**) và sản phẩm bán chạy (**17 sản phẩm**) khớp truy vấn độc lập. Với kỳ tương lai, từng nguyên liệu có nhập/tiêu hao kỳ bằng 0 và tồn cuối kỳ giữ nguyên theo đúng đơn vị, xác nhận số dư trước kỳ.

## Transaction và concurrency

Suite PostgreSQL hiện hành đã chạy `test_branch_creation_commits_as_one_api_operation`, `test_invalid_hr_payload_preserves_saved_data`, `test_input_limits_and_receipt_rollback`, `test_concurrent_assignments`, `test_sales_payment_lock_with_two_connections` (bao gồm cấp số phục vụ cạnh tranh và thanh toán hai connection) và `test_sales_transition_timestamps_are_taken_after_row_lock`. Các test này chạy trong pytest 100/100 PASS trên CI; không sửa SQL frozen.

## EXPLAIN (ANALYZE, BUFFERS)

Đã chạy `ANALYZE` trước đo trên 60 đơn. Đây là số liệu demo, không chứng minh tải production. Truy vấn tồn kho dùng view. Truy vấn nhóm tiền hàng trong bảng là **trước giảm giá**, chỉ minh họa plan tổng hợp từ dòng đơn, không đại diện doanh thu thực. Đối chiếu doanh thu phía trên đã tính đủ giảm giá; không suy diễn plan bên trong function `fn_hr_revenue`.

| Nhóm | Tham số / số dòng | Execution time | Plan chính | Index |
| --- | --- | ---: | --- | --- |
| Đơn theo chi nhánh/ngày | `CN_DEMO_1`, 30 ngày; 20 dòng | 0,034 ms | Seq Scan + Sort | Không dùng |
| Chi tiết đơn/dòng | `DEMO0001`; 1 dòng | 0,027 ms | Nested Loop, hai Seq Scan | Không dùng |
| Tồn kho | `CN_DEMO_1`; 15 dòng | 0,239 ms | Hash Right Join, HashAggregate | Không dùng |
| Tiền hàng trước giảm giá theo ngày/chi nhánh | 30 nhóm | 0,118 ms | Hash Join + HashAggregate | Không dùng |
| Cây quản lý Recursive CTE | tất cả gốc; 15 dòng | 0,080 ms | Recursive Union + Hash Join | Không dùng |

Sequential Scan trên bộ dữ liệu nhỏ là lựa chọn của planner, không phải finding hiệu năng. Không thêm index.

## Browser và checklist nghiệm thu thủ công

**Browser smoke: PASS** tại [CI run 47668238270](https://github.com/theanh-28/food-beverage-chain-management/actions/runs/47668238270), job `browser`: Playwright 1.56.0 trong image Ubuntu Noble cố định, FastAPI thật và PostgreSQL 17 riêng. `/ready` trả 200 trước khi mở browser. Đã kiểm tra dashboard mẫu, danh sách nhân viên/sản phẩm, tạo phiếu nhập bằng nhân viên có quyền/ca, thời điểm 21:00 Việt Nam tương ứng 14:00 UTC khi browser dùng timezone `America/New_York`, tạo đơn giao hàng đủ thông tin, món chính/topping, xác nhận, thanh toán, chế biến, hoàn tất, doanh thu/tồn đối chiếu API/SQL, và editor đơn A bị đóng/vô hiệu khi chọn B. Node regression kiểm tra thêm trường hợp giao hàng thiếu thông tin. Đây là smoke cho kịch bản demo, không thay thế nghiệm thu thủ công mọi nhánh giao diện.

Checklist nếu leader muốn diễn tập thêm: xem quyền và phân công trên `/employees`; thử đơn tại chỗ/mang đi, lỗi nhập thiếu, rollback phiếu trùng nguyên liệu, và thao tác ngoài ca trên database demo của ngày trình diễn.

## Kết luận phạm vi M5B

Bằng chứng SQL CI, dữ liệu demo và browser smoke được ghi ở trên. Chưa merge PR hoặc nâng cấp database chính. Không đổi migration 001–005, SQL nghiệp vụ, contract, schema hoặc Registry.
