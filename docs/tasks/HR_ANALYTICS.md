# Phân công SQL - HR & Analytics

**Phụ trách:** Lê Ngọc Hiển. **Nhánh:** `feat/sql-hr-analytics`. **Phạm vi:** `CHI_NHANH`, `NHAN_VIEN`, `NHAN_VIEN_QUYEN`, `PHAN_CONG`, 10 operation HR và 4 operation Analytics. Input/output chuẩn: [SQL_CONTRACTS.md](../SQL_CONTRACTS.md).

## Mục tiêu và vai trò liên module

Triển khai R1-R4, R15 và B01-B05: chi nhánh, nhân viên, người phụ trách, cây quản lý, quyền, phân công và báo cáo. Đây là module phải chốt trước database object kiểm tra quyền/phân công để Sales và Inventory gọi. Analytics chỉ đọc số tiền/trạng thái chính thức từ Sales và nhập/tiêu hao từ Inventory, không tính lại theo quy ước khác.

| Operation | Skeleton | Công việc và nghiệm thu |
|---|---|---|
| `hr.list_branches` | `database/modules/hr_analytics/queries/list_branches.sql` | Branch và người phụ trách theo status. |
| `hr.save_branch` | `procedures/save_branch.sql` | R1/B02; một procedure tạo branch và employee phụ trách trong cùng transaction deferred, không tách hai HTTP request. |
| `hr.list_employees` | `queries/list_employees.sql` | Nhân viên theo branch. |
| `hr.employee_detail` | `queries/employee_detail.sql` | Chi tiết, cấp trên, quyền. |
| `hr.save_employee` | `procedures/save_employee.sql` | Không self-manager/cycle; dữ liệu R2-R3. |
| `hr.management_tree` | `queries/management_tree.sql` | Recursive CTE, output depth/path thống nhất leader. |
| `hr.list_permissions` | `queries/list_permissions.sql` | Quyền của nhân viên. |
| `hr.save_permissions` | `procedures/save_permissions.sql` | Thay tập quyền theo JSON lines đã chốt. |
| `hr.list_assignments` | `queries/list_assignments.sql` | Phân công theo employee/branch/date. |
| `hr.save_assignment` | `procedures/save_assignment.sql` | Không chồng ca, giờ kết thúc sau bắt đầu. |
| `analytics.dashboard` | `queries/dashboard.sql` | Card tổng quan theo filter. |
| `analytics.revenue` | `queries/revenue.sql` | Doanh thu đơn đã thanh toán theo `group_by`: `day`, `branch`, `sales_channel`. |
| `analytics.top_products` | `queries/top_products.sql` | Số lượng/tiền hàng trước giảm, xếp hạng nếu cần. |
| `analytics.inventory_flow` | `queries/inventory_flow.sql` | Nhập, tiêu hao đơn hoàn tất, tồn suy diễn. |

## Thứ tự, kỹ thuật và test

1. Xây dựng `fn_check_employee_permission`; dùng `fn_calculate_order_totals` và `fn_calculate_inventory` khi Analytics tích hợp.
2. Làm query danh mục, permissions, assignments; tiếp đến write transaction/cycle/overlap.
3. Làm management tree Recursive CTE và analytics sau khi Sales/Inventory cung cấp object chính thức.
4. Dùng JOIN, CTE/Recursive CTE, GROUP BY/HAVING, Window Function, View, Function/Procedure, Trigger, Transaction, Index và EXPLAIN ANALYZE khi phù hợp với operation.

Test bắt buộc: người phụ trách khác branch; FK vòng commit hợp lệ/không hợp lệ; tự quản lý/chu trình; ca chồng hoặc giờ sai; quyền/phân công không bao phủ giao dịch; doanh thu bao gồm đơn chưa thanh toán; ranking/tồn tính sai. PR từ `feat/sql-hr-analytics` cần SQL, test, migration object (nếu có), phân tích dependency và contract/Registry; leader review mọi đổi schema.
