# SQL contracts

| ID | owner | R/B | SQL path | API | input | output | transaction | status |
|---|---|---|---|---|---|---|---|---|
| sales.list_orders | Hoàng Hoài Nam | R6,R9,R10 / B06-B11 | `modules/sales/queries/list_orders.sql` | GET `/api/orders` | branch_id?, date_from?, date_to? | order summary rows | no | PENDING |
| sales.order_detail | Hoàng Hoài Nam | R7-R10 / B06-B11 | `modules/sales/queries/order_detail.sql` | GET `/api/orders/{id}` | order_id:string | order and line rows | no | PENDING |
| sales.create_order | Hoàng Hoài Nam | R6-R10 / B02,B06-B11 | `modules/sales/procedures/create_order.sql` | POST `/api/orders` | documented JSON request | order_id, totals/status | yes | PENDING |
| inventory.list_stock | Lê Nguyễn Trung Kiên | R15 / B05,B07 | `modules/inventory/queries/list_stock.sql` | GET `/api/inventory` | branch_id? | ingredient, received, consumed, remaining, threshold | no | PENDING |
| inventory.list_products | Lê Nguyễn Trung Kiên | R5,R11,R12 | `modules/inventory/queries/list_products.sql` | GET `/api/products` | status? | product rows | no | PENDING |
| inventory.create_receipt | Lê Nguyễn Trung Kiên | R13,R14 / B02,B05 | `modules/inventory/procedures/create_receipt.sql` | POST `/api/receipts` | receipt header + lines | receipt id | yes | PENDING |
| hr.list_branches | Lê Ngọc Hiển | R1-R4 / B02-B04 | `modules/hr_analytics/queries/list_branches.sql` | GET `/api/branches` | active? | branch rows | no | PENDING |
| hr.list_employees | Lê Ngọc Hiển | R2-R4 / B02-B04 | `modules/hr_analytics/queries/list_employees.sql` | GET `/api/employees` | branch_id? | employee rows | no | PENDING |
| analytics.dashboard | Lê Ngọc Hiển | R15 | `modules/hr_analytics/queries/dashboard.sql` | GET `/api/analytics/dashboard` | branch/date filters | revenue, orders, low stock, products | no | PENDING |

All pending operations must return `SQL_NOT_IMPLEMENTED`; no placeholders may execute. Detailed module contracts and acceptance criteria are in task files.
