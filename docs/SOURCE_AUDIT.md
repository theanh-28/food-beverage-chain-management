# Kiểm kê source do nhóm phát triển

Baseline: `a7e48572036d6b97e739fa56c8981e191b3713df`. Danh sách này gồm source, script, test và cấu hình theo Git; bỏ qua `uv.lock`, dữ liệu JSON preview, binary và dependency bên thứ ba. Trạng thái “giữ nguyên” nghĩa là file đã được rà soát trong nhiệm vụ readability và không cần sửa để giải thích luồng chính; các chi tiết nghiệp vụ SQL nằm trong [bốn bản chú giải](CODE_READING_GUIDE.md).

Phân loại đầu vào: migration 001 **thiếu comment, DDL cô đọng**; migration
002–005 và ba SQL object là **frozen, chỉ chú giải bên ngoài**; các SQL runtime
đa số **có header nhưng chưa giải thích đều input/output và nghiệp vụ**;
Registry/API/script **thiếu giải thích invariant**; `management.js`,
`workflow.js` và template **quá cô đọng**. Các file test ngắn có tên rõ nghĩa;
test transaction/concurrency được bổ sung mô tả cơ chế khóa. Bảng dưới ghi
kết quả rà soát sau khi thực hiện các bổ sung trong branch này.

Vòng hoàn thiện trên PR #11 đã đối chiếu **38/38 file SQL operation** với
`BUSINESS_RULES.md` và `SQL_CONTRACTS.md`: 10 HR, 4 Analytics, 14 Inventory,
10 Sales. Mỗi file có lời giải thích chức năng, tham số, kết quả, quy tắc
nghiệp vụ và cơ chế SQL phù hợp độ phức tạp. Các hàng SQL operation trong bảng
dưới được đánh dấu đã bổ sung chú giải; file fixture/technical vẫn được phân
biệt với operation nghiệp vụ. Không đổi token SQL thực thi.

| File | Nhóm | Kết quả audit |
| --- | --- | --- |
| `.env.example` | Cấu hình | Đã rà soát; giữ nguyên |
| `.gitattributes` | Cấu hình | Đã rà soát; giữ nguyên |
| `.github/workflows/ci.yml` | Cấu hình | Đã rà soát; giữ nguyên |
| `.python-version` | Cấu hình | Đã rà soát; giữ nguyên |
| `Dockerfile` | Cấu hình | Đã rà soát; giữ nguyên |
| `app/__init__.py` | Backend | File khởi tạo ngắn; giữ nguyên |
| `app/api/__init__.py` | Backend | File khởi tạo ngắn; giữ nguyên |
| `app/api/operations.py` | Backend | Đã bổ sung chú giải hoặc định dạng |
| `app/api/system.py` | Backend | Đã bổ sung chú giải hoặc định dạng |
| `app/config.py` | Backend | Đã bổ sung chú giải hoặc định dạng |
| `app/db/__init__.py` | Backend | File khởi tạo ngắn; giữ nguyên |
| `app/db/connection.py` | Backend | Đã bổ sung chú giải hoặc định dạng |
| `app/db/executor.py` | Backend | Đã bổ sung chú giải hoặc định dạng |
| `app/db/registry.py` | Backend | Đã bổ sung chú giải hoặc định dạng |
| `app/main.py` | Backend | Đã bổ sung chú giải hoặc định dạng |
| `app/static/css/app.css` | Frontend | Đã bổ sung chú giải hoặc định dạng |
| `app/static/js/api.js` | Frontend | Đã bổ sung chú giải hoặc định dạng |
| `app/static/js/app.js` | Frontend | Đã bổ sung chú giải hoặc định dạng |
| `app/static/js/management.js` | Frontend | Đã bổ sung chú giải hoặc định dạng |
| `app/static/js/workflow.js` | Frontend | Đã bổ sung chú giải hoặc định dạng |
| `app/templates/base.html` | Template | Đã bổ sung chú giải hoặc định dạng |
| `app/templates/management.html` | Template | Đã bổ sung chú giải hoặc định dạng |
| `app/templates/page.html` | Template | Đã bổ sung chú giải hoặc định dạng |
| `app/templates/workflow.html` | Template | Đã bổ sung chú giải hoặc định dạng |
| `compose.yaml` | Cấu hình | Đã rà soát; giữ nguyên |
| `database/migrations/001_create_tables.sql` | Migration | Frozen; chú giải bên ngoài |
| `database/migrations/002_base_constraints.sql` | Migration | Frozen; chú giải bên ngoài |
| `database/migrations/003_review_schema_alignment.sql` | Migration | Frozen; chú giải bên ngoài |
| `database/migrations/004_install_business_objects.sql` | Migration | Frozen; chú giải bên ngoài |
| `database/migrations/005_nonempty_identifiers.sql` | Migration | Frozen; chú giải bên ngoài |
| `database/modules/hr_analytics/hr_objects.sql` | SQL object | Frozen; chú giải bên ngoài |
| `database/modules/hr_analytics/procedures/save_assignment.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/procedures/save_branch.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/procedures/save_employee.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/procedures/save_permissions.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/queries/dashboard.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/queries/employee_detail.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/queries/inventory_flow.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/queries/list_assignments.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/queries/list_branches.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/queries/list_employees.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/queries/list_permissions.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/queries/management_tree.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/queries/revenue.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/queries/top_products.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/hr_analytics/tests/report_fixture.sql` | SQL runtime/fixture | Có header/fixture; giữ nguyên |
| `database/modules/inventory/inventory_objects.sql` | SQL object | Frozen; chú giải bên ngoài |
| `database/modules/inventory/procedures/create_receipt.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/procedures/save_ingredient.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/procedures/save_product.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/procedures/save_recipe.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/procedures/save_supplier.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/procedures/update_threshold.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/queries/list_ingredients.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/queries/list_products.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/queries/list_receipts.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/queries/list_stock.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/queries/list_suppliers.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/queries/low_stock.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/queries/product_detail.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/queries/receipt_detail.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/inventory/tests/fixture.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/procedures/add_line.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/procedures/change_status.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/procedures/confirm_order.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/procedures/create_draft.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/procedures/delete_line.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/procedures/pay_order.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/procedures/update_line.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/procedures/update_order.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/queries/list_orders.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/queries/order_detail.sql` | SQL runtime/fixture | Đã bổ sung chú giải hoặc định dạng |
| `database/modules/sales/sales_objects.sql` | SQL object | Frozen; chú giải bên ngoài |
| `database/technical/list_tables.sql` | SQL runtime/fixture | Có header/fixture; giữ nguyên |
| `pyproject.toml` | Cấu hình | Đã rà soát; giữ nguyên |
| `scripts/browser_smoke.py` | Script | Đã bổ sung chú giải hoặc định dạng |
| `scripts/migrate.py` | Script | Đã bổ sung chú giải hoặc định dạng |
| `scripts/mvp_acceptance.py` | Script | Đã bổ sung chú giải hoặc định dạng |
| `scripts/seed_demo.py` | Script | Đã bổ sung chú giải hoặc định dạng |
| `tests/conftest.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/fixtures/sql/block_comment_echo.sql` | SQL runtime/fixture | Có header/fixture; giữ nguyên |
| `tests/fixtures/sql/comments_only.sql` | SQL runtime/fixture | Có header/fixture; giữ nguyên |
| `tests/fixtures/sql/echo.sql` | SQL runtime/fixture | Có header/fixture; giữ nguyên |
| `tests/fixtures/sql/typed_params.sql` | SQL runtime/fixture | Có header/fixture; giữ nguyên |
| `tests/test_api.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_business_api_acceptance.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_business_migration.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_database.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_health.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_hr_analytics.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_inventory.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_management_pages.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_pages.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_sales_api_integration.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_sales_sql.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_sql_executor.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/test_system_status.py` | Test | Đã bổ sung chú giải hoặc định dạng |
| `tests/workflow_frontend.test.cjs` | Test | Đã bổ sung chú giải hoặc định dạng |

Tổng: 98 file. Tám file frozen gồm năm migration và ba SQL object; không sửa byte hoặc checksum.
