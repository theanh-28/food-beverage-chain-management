# Quản lý kho – issue #2

Nhánh `feat/sql-inventory` triển khai 14 operation trong Registry. Đề xuất DDL nằm ở `inventory_objects.sql`. Leader cấp số migration và duyệt trước khi bật các operation. Chạy `uv run pytest -q tests/test_inventory.py` với PostgreSQL theo hướng dẫn của kho. Test bật các operation trong Registry tạm thời và kiểm tra qua API thật.

## Danh mục, công thức và phiếu nhập

- Tạo hoặc cập nhật bằng mã. Thuộc tính bỏ qua giữ giá trị cũ. Trường nullable có thể xóa bằng JSON null. Giá bán mới áp dụng cho lần bán sau. Đơn giá chốt vẫn nằm ở dòng đơn.
- Tạo sản phẩm rồi khai báo công thức bằng danh sách các cặp nguyên liệu – định lượng. Mỗi lần lưu sẽ thay cả danh sách trong cùng transaction. Lỗi ở một dòng khôi phục công thức trước đó. Dòng bán yêu cầu sản phẩm có công thức, kể cả topping. Khi sản phẩm đã có dòng đơn, muốn đổi công thức hoặc đổi tên/size/loại thì tạo mã sản phẩm mới.
- Dùng trạng thái để ngừng sử dụng danh mục. Đơn vị nguyên liệu được giữ cố định sau khi dùng trong công thức, phiếu nhập hoặc ngưỡng tồn.
- Phiếu nhập gọi hàm HR `fn_check_employee_permission(employee_id, 'NHAP_HANG', branch_id, received_at)`. HR và Inventory dùng mã quyền nhập hàng đã duyệt `NHAP_HANG`. Mã phân biệt chữ hoa, chữ thường và không có khoảng trắng ở hai đầu. Khi quyền hợp lệ, header và toàn bộ dòng được lưu trong transaction của Executor. Sequence cấp mã PN, có thể bỏ số khi rollback. Múi giờ mặc định của thời điểm nhập là Việt Nam.

## Tồn và cảnh báo

Hàm `fn_calculate_inventory(p_branch text, date_from date, date_to date)` trả số nhập, số tiêu hao trong kỳ và số còn cuối kỳ, nhóm theo chi nhánh – nguyên liệu – đơn vị. NULL bỏ bộ lọc tương ứng. Ngưỡng tồn và các phát sinh nhập hoặc tiêu hao xác định các cặp cần báo cáo. Khi chưa đặt ngưỡng, màn hình kho dùng ngưỡng 0.

Tiêu hao bằng số lượng của **từng dòng** (gồm topping) nhân với định lượng công thức của mã sản phẩm. Chỉ lấy đơn ở trạng thái HOAN_TAT. Kỳ tính cả ngày đầu và cuối theo giờ Việt Nam. Schema hiện chỉ có thời điểm tạo đơn và thanh toán, vì vậy module dùng ngày tạo của đơn đã hoàn tất để phân kỳ tiêu hao. Leader cần duyệt quy ước này cho Analytics. Tồn cuối kỳ gồm cả lượng trước ngày đầu kỳ. Cảnh báo khi tồn nhỏ hơn ngưỡng.

Các hàm dùng chung và trigger cài một lần qua migration. File `tests/fixture.sql` chỉ dành cho schema kiểm thử và mô phỏng kết quả của HR.

## Quyết định đã duyệt cho R-01 và R-02

Trưởng nhóm duyệt ngày 01/12/2026 trong PR #8.

- D2-01a/b: phiếu nhập mới yêu cầu nhà cung cấp `HOP_TAC` và mọi nguyên liệu `DANG_DUNG`. Từ chối toàn bộ phiếu nếu một điều kiện sai. Trạng thái mới chỉ áp dụng cho giao dịch mới, lịch sử phiếu và công thức vẫn tra cứu được.
- D2-02: Inventory và dashboard HR dùng ngưỡng mặc định 0 cho cặp chi nhánh–nguyên liệu do `fn_calculate_inventory` trả về mà chưa có dòng `TON`. Cảnh báo khi tồn cuối kỳ nhỏ hơn ngưỡng. Tồn bằng ngưỡng không cảnh báo. Đây là quy tắc hiển thị, không tạo dòng ngưỡng và không chặn bán.

### Chuẩn bị migration

- Trước khi cấp migration, đối chiếu mã phiếu cũ với sequence, rà dòng bán thiếu công thức và trình phương án xử lý dữ liệu lịch sử. Kiểm tra thứ tự cài quyền HR, object Inventory, Sales/Analytics và thử khôi phục trên dữ liệu đại diện. Registry chờ nghiệm thu tích hợp.

## Kiểm thử tích hợp với Sales và HR thật

Chạy trên PostgreSQL thử nghiệm. Tạo worktree tạm từ commit Inventory cần kiểm tra, rồi lấy SQL Sales và HR đã review vào worktree đó. Hai commit dưới đây tương ứng với review ngày 02/12/2026. Đặt `DATABASE_URL` cho database thử nghiệm.

```sh
git worktree add --detach ../inventory-integration HEAD
cd ../inventory-integration
git restore --source=cca7283 --worktree -- database/modules/sales
git restore --source=8277048 --worktree -- database/modules/hr_analytics
uv sync --locked --extra dev
uv run --locked pytest -q tests/test_inventory.py::test_inventory_sales_hr_end_to_end
```

Test dùng schema riêng, nạp hàm phân quyền HR thật và bật operation trong bộ nhớ của tiến trình test. Kịch bản kiểm tra quyền nhập hàng, trigger yêu cầu công thức qua API Sales, món có topping và giảm giá, doanh thu khi đã thanh toán và tồn kho trước/sau khi hoàn tất. Kết quả cảnh báo được đối chiếu với dashboard trên cùng chi nhánh, không giới hạn ngày. Hai quyết định về thay công thức và ngày phân kỳ vẫn chờ trưởng nhóm chốt tại [SQL_CONTRACTS.md](../../../docs/SQL_CONTRACTS.md).
