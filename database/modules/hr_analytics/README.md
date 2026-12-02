# SQL nhân sự và thống kê – issue #4

Các file trong `queries/` và `procedures/` nhận tham số Psycopg đúng theo 14 operation đã đăng ký. `hr_objects.sql` là DDL đề xuất. Leader cấp số cho migration, đưa file vào `database/migrations/` và duyệt trước khi bật operation trong Registry.

## Kiểm tra quyền bán hàng hoặc nhập hàng

Sales và Inventory gọi trong transaction xử lý giao dịch, truyền mã quyền tương ứng với dữ liệu phân quyền của nhóm. Ví dụ:

```sql
SELECT allowed, reason_code
FROM fn_check_employee_permission('NV01', 'SELL', 'CN01', '2026-03-02 08:30+07');
```

Trưởng nhóm đã duyệt `SELL` cho bán hàng và `NHAP_HANG` cho nhập hàng. HR cấp đúng mã để Sales và Inventory kiểm tra. Mã phân biệt hoa thường và không có khoảng trắng ở hai đầu. [Quyết định tại PR #6](https://github.com/theanh-28/food-beverage-chain-management/pull/6#discussion_r4742654505)

Kết quả là một dòng. Khi được phép, `reason_code` là NULL. Khi từ chối, thứ tự xét là nhân viên tồn tại → đang làm → chi nhánh tồn tại → đang hoạt động → có quyền → có ca bao phủ tại chi nhánh. Ngày và giờ tính theo Việt Nam. Ca có hiệu lực từ giờ bắt đầu đến ngay trước giờ kết thúc.

## Ghi dữ liệu nhân sự

- Tạo chi nhánh kèm object nhân viên phụ trách mới trong cùng transaction. Khi đổi người phụ trách, gửi `manager: {"employee_id":"NV02"}` trỏ tới người đang làm ở chi nhánh. Các cập nhật hồ sơ nhân viên dùng `hr.save_employee`.
- Khi cập nhật, bỏ qua một thuộc tính sẽ giữ giá trị cũ. Gửi `manager_id: null` để xóa cấp trên của nhân viên. Cây quản lý trả `path` dạng `text[]`, tính từ gốc đang xem, gốc có `depth=0`, theo quyết định chung đã duyệt ngày 02/12/2026.
- `hr.save_permissions` thay toàn bộ tập quyền. `permissions=[]` thu hồi tất cả. Phân công mới chỉ gửi `employee_id` và thông tin ca. Khi sửa phải có cả `employee_id` và `assignment_no`. Hai ca liền kề được phép.
- Các hàm ghi dùng transaction của Executor ở isolation mặc định READ COMMITTED. Thay đổi cây quản lý/người phụ trách lấy khóa bảng theo cùng thứ tự. Thay quyền hoặc lưu ca lấy khóa theo nhân viên trước khi đọc dữ liệu liên quan.

## Báo cáo và kiểm thử

Doanh thu và số đơn trên dashboard tính theo đơn đã thanh toán, lọc theo ngày thanh toán ở Việt Nam, gồm cả hai đầu khoảng ngày. Tiền phải trả lấy từ `fn_calculate_order_totals` của Sales. Sản phẩm bán chạy xếp theo tổng số lượng, giá trị hàng dùng đơn giá chốt trước giảm. Dashboard lấy mã sản phẩm nhỏ nhất khi đồng hạng. Nhập, tiêu hao và tồn lấy từ `fn_calculate_inventory` của Inventory. Theo D2-02, dashboard chỉ đếm các cặp chi nhánh–nguyên liệu do `fn_calculate_inventory` trả về có tồn cuối kỳ nhỏ hơn ngưỡng. Cặp chưa có dòng `TON` dùng ngưỡng 0. Tồn bằng ngưỡng không cảnh báo. Khi đối chiếu với `inventory.low_stock`, dùng cùng chi nhánh và cùng mốc tồn cuối kỳ. [Quyết định tại PR #8](https://github.com/theanh-28/food-beverage-chain-management/pull/8#discussion_r4757234049)

Chạy `uv run pytest -q tests/test_hr_analytics.py` với `DATABASE_URL` trỏ tới PostgreSQL thử nghiệm. Test tạo schema riêng, cài foundation và DDL đề xuất, đọc SQL theo đường dẫn Registry và xóa schema sau khi chạy. Một test bật Registry tạm thời để kiểm tra commit và rollback qua API/Executor. `tests/report_fixture.sql` trong thư mục module chỉ mô phỏng đầu ra Sales/Inventory cho kiểm thử. Khi hai hàm chính thức đã tích hợp, leader chạy lại kiểm thử liên module trước khi mở các báo cáo phụ thuộc.
