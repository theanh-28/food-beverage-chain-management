# Bàn giao nền tảng MVP

## Trạng thái hiện hành — MVP_ACCEPTED / MAIN_MERGED

AI Architect đã review và merge [PR #10](https://github.com/theanh-28/food-beverage-chain-management/pull/10) vào `main` tại `bb45ba599ac717d2dbb6291b182336e5bee8f357`. MVP được nghiệm thu trong phạm vi SQL và browser smoke đã ghi, với 13 bảng, migration 001–005 và 38 operation IMPLEMENTED. `DATABASE_MVP_FROZEN` giữ nguyên; **database chính chưa được nâng cấp**. [MVP_ACCEPTANCE.md](MVP_ACCEPTANCE.md) ghi ma trận R1–R15/B01–B13, đối chiếu seed và EXPLAIN. [CI trên main](https://github.com/theanh-28/food-beverage-chain-management/actions/runs/47669413562) PASS pytest 100 test, Ruff, Node 4/4, SQL acceptance và browser smoke trên PostgreSQL 17 cách ly. Browser smoke không thay thế kiểm thử thủ công mọi nhánh giao diện. Các mục M3_BACKEND_READY bên dưới là checkpoint lịch sử, không phải trạng thái hiện hành.

### Kịch bản demo 5–10 phút

1. Mở `/ready` và `/api/system/status`: giới thiệu 13 bảng, 38 operation, migration checksum; mở `/employees` xem chi nhánh, quyền SELL/NHAP_HANG, ca và cây quản lý Recursive CTE.
2. Trên database demo mới seed trong ngày hoặc có ca hợp lệ, thử tạo phiếu nhập nhiều dòng tại `/inventory`; cho một dòng trùng nguyên liệu để SQL từ chối và chứng minh transaction rollback, sau đó tạo phiếu hợp lệ. Xem tồn/cảnh báo từ view/function.
3. Tại `/products`, xem công thức món chính và topping; trình bày trigger bắt buộc công thức và việc bảo toàn công thức sau lần bán đầu.
4. Tại `/sales`, tạo đơn giao hàng có tên, số điện thoại, địa chỉ; thêm món và topping, xác nhận, thanh toán một lần, chế biến, hoàn tất. Thử thao tác thanh toán lặp để minh họa ràng buộc SQL.
5. Mở `/analytics`: đối chiếu doanh thu chỉ từ đơn thanh toán và tiêu hao chỉ từ đơn hoàn tất. Nêu truy vấn độc lập và EXPLAIN trong báo cáo nghiệm thu.

Không xóa volume/database của người dùng khi chuẩn bị demo. Nếu seed đã chạy ngày trước, tạo phân công mới trên database thử nghiệm hoặc dùng database demo mới; seed lặp không tự cập nhật ca.

## Checkpoint lịch sử M3

Trạng thái bàn giao khi đó: **M3_BACKEND_READY**. Không phải `PROJECT_COMPLETED`.

## Điều tra checksum 003

Git blob dùng LF có SHA-256 `adfa9d39263619c259e5ac3aca9cd0f651eb841a5eca86a2bff5137c6f99aae2`, trùng checksum PostgreSQL. `core.autocrlf=true` từng làm working tree thành CRLF (`c894…`). `.gitattributes` cố định LF cho migration; khôi phục raw Git blob cho 003 làm byte, image Docker và PostgreSQL khớp lại. Volume cũ được giữ nguyên; migration chạy lại thành công.

> Trạng thái tại checkpoint M3: **M3_BACKEND_READY**. Precision decimal, readiness nghiệp vụ và contract `sales.update_line` đã hoàn tất; 38 operation đã kích hoạt. M4 và nâng cấp database chính chưa thực hiện tại thời điểm đó.

Rehearsal M3B trên PostgreSQL 17/Docker cách ly: acceptance `10 passed`, migration safety `14 passed`, full suite `82 passed`, Ruff và diff check PASS; warning Starlette/AnyIO đã biết vẫn còn 1.

## Kết quả

Nền tảng gồm DDL PostgreSQL 17 cho 13 bảng, migration/checksum, FastAPI/Psycopg executor/registry, giao diện operation dùng chung, Preview Mode, Docker và CI. Migration 004 cài SQL nghiệp vụ HR & Analytics → Inventory → Sales; 38 operation runtime đã được kích hoạt tại M3B. PDF gốc không được commit vì chứa dữ liệu cá nhân.

## Lệnh chạy

`Copy-Item .env.example .env; docker compose up --build` khởi động giao diện tại `http://localhost:8000`, Swagger tại `/docs` và PostgreSQL tại `localhost:5432`. Chạy test bằng `docker compose exec app pytest -q`, lint bằng `docker compose exec app ruff check .`, và migration bằng `docker compose exec app python scripts/migrate.py`.

## Kết quả kiểm chứng

Rehearsal M2 dùng Python 3.12, uv và PostgreSQL 17 cách ly. `tests/test_business_migration.py` kiểm tra fresh/upgrade/data/collision/rollback/replay/sequence; cross-module và toàn suite phải PASS trước delivery. Migration chạy lại không reset sequence, checksum 001–003 giữ nguyên và Registry vẫn PENDING.

## Triển khai và phục hồi migration 004

Trước database thật: tạo và kiểm tra backup, xác nhận quyền triển khai, mở cửa sổ bảo trì không có tiến trình nghiệp vụ ghi dữ liệu, rồi chạy runner một lần. Preflight sẽ dừng nếu schema đích có object trùng tên hoặc có dòng bán lịch sử thiếu công thức. Khi bị chặn, không DROP object, không sửa dữ liệu tùy tiện và không sửa checksum; giữ database nguyên trạng, thu thập lỗi và xin quyết định xử lý riêng.

Runner bao migration trong transaction. Lỗi preflight, DDL, sequence hoặc smoke test rollback toàn bộ 004 và không ghi history thành công. Recovery là xác minh dữ liệu/object/history còn nguyên, khôi phục backup nếu có thay đổi ngoài runner, giải quyết nguyên nhân đã duyệt rồi chạy lại.

## Công việc tiếp theo

Checkpoint tiếp theo là quyết định các blocker M3A và M3B kích hoạt Registry. Không tự chuyển operation sang `IMPLEMENTED` chỉ vì migration 004 hoặc 38-operation acceptance đã thành công.

## Kết quả M3A

Toàn bộ 38 operation đã được gọi và assert qua FastAPI/Registry/SqlExecutor/PostgreSQL với migration 001–004 và dependency thật. Ba finding M3A đã được giải quyết theo quyết định M3B và Registry runtime đã bật đúng 38 operation.

## Trạng thái GitHub

Kho mã nguồn: `https://github.com/theanh-28/food-beverage-chain-management.git`. PR #1 đã được merge vào `main` và nhánh review đã được xóa. Commit và remote SHA hiện hành được ghi trong thông điệp bàn giao sau lần cập nhật này.
