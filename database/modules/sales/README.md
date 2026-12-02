# Sales – issue #3

Các operation runtime trong `queries/` và `procedures/` gọi SQL object do module Sales đề xuất trong `sales_objects.sql`. File object là DDL proposal, không phải migration tự chạy trong runtime. CI cài DDL này trong test transaction/schema cô lập để kiểm thử; môi trường ứng dụng chưa được cài DDL production. Theo quy ước repository, leader cần cấp số migration tuần tự và review dependency trước khi triển khai.

## Phạm vi trong nhánh

- `sales.list_orders`, `sales.order_detail`: truy vấn danh sách và chi tiết đơn; chi tiết dùng `fn_calculate_order_totals`.
- `sales.create_draft`: tạo đơn nháp, sinh mã đơn và số phục vụ theo chi nhánh/ngày Việt Nam; timestamp và kiểm quyền được xác định sau advisory lock. Nếu phải chờ qua nửa đêm, function lấy lock cho ngày Việt Nam mới trước khi cấp số.
- `sales.add_line`: khóa đơn, kiểm tra sản phẩm đang bán, quy tắc đồ uống/topping và chốt giá hiện tại.
- `sales.update_line`, `sales.delete_line`: chỉ sửa đơn nháp chưa thanh toán; xóa dòng cha khi còn topping bị từ chối.
- `sales.update_order`: cập nhật kênh, giảm giá, thông tin khách; kênh chỉ đổi khi NHAP.
- `sales.confirm_order`: khóa đơn, sau đó lấy timestamp nghiệp vụ, kiểm quyền SELL, yêu cầu món chính, chốt giá.
- `sales.pay_order`: khóa dòng đơn hàng trong transaction READ COMMITTED để chống thanh toán trùng; timestamp thanh toán lấy sau khi có khóa; chỉ nhận `TIEN_MAT`/`CHUYEN_KHOAN`, kiểm tra reference theo D2-01 đã được leader duyệt.
- `sales.change_status`: khóa đơn rồi lấy timestamp/kiểm quyền SELL; áp dụng state machine; chỉ hủy `NHAP`/`DA_XAC_NHAN` chưa thanh toán theo D2-02 đã được leader duyệt.

## Phụ thuộc liên module

- HR: `fn_check_employee_permission(employee_id, permission, branch_id, occurred_at)`; Sales truyền mã quyền `SELL`.
- Inventory: danh mục sản phẩm trong `san_pham`; Sales không tự kiểm tra tồn kho và không giữ kho (B13).
- Analytics: `fn_calculate_order_totals` là nguồn tính tổng tiền chính thức.

## Cài đặt và kiểm thử

Leader cần tích hợp DDL từ `sales_objects.sql` vào migration mới sau khi review. Không sửa các migration foundation 001–003. GitHub Actions hiện chạy migration foundation, Ruff và pytest. Toàn bộ test SQL ghi (happy path, validation, payment, cancellation), test `list_orders` và test concurrency/API đều chạy trong schema ngẫu nhiên riêng; foundation migrations 001–003 được cài trong schema đó, `search_path` không có fallback `public`, cleanup chỉ dùng `DROP SCHEMA ... CASCADE`. Một regression test tạo sequence sentinel trong schema ngoài, chạy DDL Sales trong schema riêng và xác nhận sequence bên ngoài không bị tiêu thụ. Test Sales cài DDL với HR permission stub, sau đó kiểm tra happy path và các trường hợp biên: delivery thiếu thông tin, quyền bị từ chối, topping sai cha/lồng cấp, xóa dòng cha khi còn topping, số lượng không hợp lệ, giảm giá phần trăm/số tiền, chốt giá tại xác nhận, sửa/xóa sau thanh toán và chuyển trạng thái sai. Một API integration test khác tạm bật trạng thái IMPLEMENTED trong bộ nhớ cho đúng 10 Sales operations, gọi lần lượt qua FastAPI TestClient và SqlExecutor thật trong schema cô lập; test không sửa Registry source và kiểm tra cả HTTP 400/rollback cho xác nhận đơn rỗng. HR permission trong test vẫn là stub, chưa thay thế tích hợp với function HR thật. Test concurrency dùng các kết nối PostgreSQL độc lập, theo dõi PID chặn bằng `pg_blocking_pids` và statement timeout; kiểm tra cấp số phục vụ đồng thời, thanh toán trùng và hai thứ tự khóa sản phẩm Sales/Inventory. Test transition giữ row lock ở một connection, để connection khác gọi confirm/pay/change_status rồi kiểm timestamp và HR audit sau khi nhả khóa. Bộ test còn bao phủ tab/newline-only trong customer delivery, rollback khi cập nhật dữ liệu giao hàng không hợp lệ, phương thức thanh toán hợp lệ/không hợp lệ, chính sách hủy, tổng tiền suy diễn vượt `numeric(14,2)` nhưng vẫn đọc được, từ chối discount vượt miền cột, và chặn integer ngoài int4 bằng HTTP 422. Tổng tiền suy diễn dùng `numeric` không giới hạn; cột lưu discount vẫn `numeric(14,2)`. D2-03 giới hạn MVP một lần thanh toán/một phương thức; split payment và refund được deferred. CI trên head `43ea897` chạy Ruff PASS và pytest 34 passed, 1 warning (PostgreSQL 17.12): https://github.com/theanh-28/food-beverage-chain-management/actions/runs/46868781321. Test API hiện xác nhận đường đi Decimal không lỗi và tổng lớn vẫn đọc được, nhưng các assertion đang chuyển kết quả sang `float`; chưa chứng minh giữ chính xác từng cent qua JSON/JavaScript với tổng suy diễn không giới hạn. Cần chốt contract serialize decimal đầu ra (đề xuất chuỗi decimal) trước khi khẳng định precision end-to-end.

## Trạng thái review và triển khai

- D2-01 (phương thức thanh toán), D2-02 (hủy đơn), D2-03 (phạm vi MVP) đã được leader phê duyệt và được ghi nhận trong `docs/SQL_CONTRACTS.md`.
- Tất cả 10 finding R-01–R-10 đã được leader resolve; cả 12 review threads trên PR #9 đang resolved. Tuy nhiên formal review state của PR vẫn là `CHANGES_REQUESTED`; các comment D2 được duyệt không thay thế formal `APPROVED` review.
- DDL vẫn là proposal, chưa được cấp số migration hoặc triển khai production. Không bật Registry/đánh dấu IMPLEMENTED và không merge trước khi leader nghiệm thu.
- Đã kiểm thử cả 10 operation qua API/Executor thật trong schema cô lập; HR trong test Sales vẫn là stub. Inventory README báo cáo một lần chạy combined-worktree 57 passed, 1 warning với Sales `43ea897`/HR `8277048`/Inventory `f481fb7`, nhưng chưa có log/artefact độc lập được xác minh. CI Inventory mới nhất trên `db175f6` là 27 passed, 1 skipped (test tích hợp bị skip trên nhánh module riêng); cần lưu log hoặc chạy lại trên snapshot ba module mới nhất trước khi đóng gate tích hợp thật.


### Các quyết định chung và gate còn lại (02/12/2026)

- Leader đã APPROVED cả năm quy ước chung: timestamp nghiệp vụ Sales sau lock; tổng suy diễn `numeric` không ép precision và tham số integer dùng int4; HR `management_tree.path` là `text[]`; `inventory.save_recipe` thay toàn bộ recipe trước khi sản phẩm có dòng đơn và giữ lịch sử; tiêu hao tính theo ngày tạo đơn `HOAN_TAT` theo giờ Việt Nam.
- Quyết định trên không thay đổi schema, không hồi tố dữ liệu và không phải migration approval.
- Gate Decimal/JSON/JavaScript đã được nêu tại PR #9 comment https://github.com/theanh-28/food-beverage-chain-management/pull/9#issuecomment-7352095988. Chưa tự ý đổi API response contract; chờ leader xác nhận decimal đầu ra là chuỗi hay giới hạn miền số.
- DDL vẫn là proposal; Registry PENDING; chưa cấp migration number, chưa bật operation và chưa merge.
