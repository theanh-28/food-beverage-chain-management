# Phân công SQL - Inventory

**Phụ trách:** Lê Nguyễn Trung Kiên. **Nhánh:** `feat/sql-inventory`. **Phạm vi:** `SAN_PHAM`, `NGUYEN_LIEU`, `CONG_THUC`, `NHA_CUNG_CAP`, `PHIEU_NHAP`, `CHI_TIET_NHAP`, `TON` và 14 operation `inventory.*`. Xem input/output chuẩn tại [SQL_CONTRACTS.md](../SQL_CONTRACTS.md).

## Mục tiêu và dependency

Thực hiện R5, R11-R15 và B02, B05, B07, B12-B13: danh mục, công thức, phiếu nhập nhiều dòng, tồn suy diễn, ngưỡng và cảnh báo. HR cung cấp quyền nhập/phân công; Sales cung cấp đơn hoàn tất để tính tiêu hao. Không thêm đặt trước, tự động chặn bán hoặc lưu lượng tồn/thành tiền suy diễn.

| Operation | Skeleton | Công việc và nghiệm thu |
|---|---|---|
| `inventory.list_products` | `database/modules/inventory/queries/list_products.sql` | Danh mục sản phẩm theo status. |
| `inventory.product_detail` | `queries/product_detail.sql` | Product và công thức/đơn vị. |
| `inventory.save_product` | `procedures/save_product.sql` | Tạo/sửa theo contract, bảo toàn khi đã dùng. |
| `inventory.list_ingredients` | `queries/list_ingredients.sql` | Danh mục nguyên liệu. |
| `inventory.save_ingredient` | `procedures/save_ingredient.sql` | Không đổi đơn vị lịch sử trái B13. |
| `inventory.save_recipe` | `procedures/save_recipe.sql` | Nhiều dòng, định lượng dương, ít nhất một nguyên liệu. |
| `inventory.list_suppliers` | `queries/list_suppliers.sql` | Danh mục NCC. |
| `inventory.save_supplier` | `procedures/save_supplier.sql` | Ngừng dùng thay vì xóa dữ liệu đã phát sinh. |
| `inventory.list_receipts` | `queries/list_receipts.sql` | Header phiếu nhập theo filter. |
| `inventory.receipt_detail` | `queries/receipt_detail.sql` | Dòng nguyên liệu/đơn giá của phiếu. |
| `inventory.create_receipt` | `procedures/create_receipt.sql` | Header+lines atomic, SQL sinh mã phiếu, quyền/phân công HR, không trùng nguyên liệu. |
| `inventory.list_stock` | `queries/list_stock.sql` | Nhập, tiêu hao, tồn suy diễn theo branch. |
| `inventory.update_threshold` | `procedures/update_threshold.sql` | Ngưỡng không âm cho cặp branch-nguyên liệu. |
| `inventory.low_stock` | `queries/low_stock.sql` | Cảnh báo từ cùng công thức tồn. |

## Thứ tự, object và test

1. Dùng JSON contract đã chốt và `fn_check_employee_permission`; dùng `fn_calculate_inventory` cho tồn suy diễn.
2. Hoàn thiện danh mục và công thức, rồi query phiếu nhập/dòng nhập.
3. Viết transaction phiếu nhập; sau đó View/query tồn, tiêu hao và cảnh báo từ dữ liệu chính thức.
4. Dùng View, Function/Procedure, Trigger, Transaction, Index/EXPLAIN ANALYZE khi có lý do; DDL object phải là migration mới được review.

Kiểm thử: định lượng/số lượng/đơn giá âm; sản phẩm không công thức; sửa công thức đã dùng; phiếu không có dòng; nguyên liệu lặp trong phiếu; quyền/phân công nhận hàng sai; tiêu hao topping; tồn/cảnh báo sai đơn vị. PR từ `feat/sql-inventory` gồm SQL, test, migration (nếu có), contract/Registry và dependency; không push `main` hoặc đánh dấu `IMPLEMENTED` khi chưa nghiệm thu.
