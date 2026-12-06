# Quản lý kho – issue #2

Module có 14 operation trong Registry. Logic đã review trong `inventory_objects.sql` được cài chính thức bởi migration `004_install_business_objects.sql`; Registry vẫn chờ M3 nghiệm thu trước khi bật operation. Chạy `uv run pytest -q tests/test_inventory.py` với PostgreSQL theo hướng dẫn của kho; test bật operation tạm thời và kiểm tra qua API thật.

## Danh mục, công thức và phiếu nhập

- Tạo hoặc cập nhật bằng mã. Thuộc tính bỏ qua giữ giá trị cũ. Trường nullable có thể xóa bằng JSON null. Giá bán mới áp dụng cho lần bán sau. Đơn giá chốt vẫn nằm ở dòng đơn.
- Tạo sản phẩm rồi khai báo công thức bằng danh sách các cặp nguyên liệu – định lượng. Trước khi sản phẩm có dòng bán đầu tiên, mỗi lần lưu thay toàn bộ danh sách trong một giao dịch. Lỗi ở một dòng khôi phục công thức trước đó. Dòng bán yêu cầu sản phẩm có công thức, kể cả topping. Khi sản phẩm đã có dòng đơn, muốn đổi công thức hoặc đổi tên/size/loại thì tạo mã sản phẩm mới.
- Dùng trạng thái để ngừng sử dụng danh mục. Đơn vị nguyên liệu được giữ cố định sau khi dùng trong công thức, phiếu nhập hoặc ngưỡng tồn.
- Phiếu nhập gọi hàm HR `fn_check_employee_permission(employee_id, 'NHAP_HANG', branch_id, received_at)`. HR và Inventory dùng mã quyền nhập hàng đã duyệt `NHAP_HANG`. Mã phân biệt chữ hoa, chữ thường và không có khoảng trắng ở hai đầu. Khi quyền hợp lệ, header và toàn bộ dòng được lưu trong transaction của Executor. Sequence cấp mã PN, có thể bỏ số khi rollback. Múi giờ mặc định của thời điểm nhập là Việt Nam.

## Tồn và cảnh báo

Hàm `fn_calculate_inventory(p_branch text, date_from date, date_to date)` trả số nhập, số tiêu hao trong kỳ và số còn cuối kỳ, nhóm theo chi nhánh – nguyên liệu – đơn vị. NULL bỏ bộ lọc tương ứng. Ngưỡng tồn và các phát sinh nhập hoặc tiêu hao xác định các cặp cần báo cáo. Khi chưa đặt ngưỡng, màn hình kho dùng ngưỡng 0.

Tiêu hao bằng số lượng của **từng dòng** (gồm topping) nhân với định lượng công thức của mã sản phẩm. Chỉ lấy đơn ở trạng thái HOAN_TAT. Kỳ tính cả ngày đầu và cuối theo giờ Việt Nam. Inventory và Analytics dùng ngày tạo đơn theo giờ Việt Nam để phân kỳ tiêu hao. Báo cáo tính lại theo trạng thái đơn tại thời điểm truy vấn. Ví dụ, đơn tạo ngày 01/12 và hoàn tất ngày 02/12 sẽ làm tăng tiêu hao của ngày 01/12 khi chạy lại báo cáo. Tồn cuối kỳ gồm cả lượng trước ngày đầu kỳ. Cảnh báo khi tồn nhỏ hơn ngưỡng.

Các hàm dùng chung và trigger cài một lần qua migration. File `tests/fixture.sql` chỉ dành cho schema kiểm thử và mô phỏng kết quả của HR.

## Quyết định đã duyệt cho R-01 và R-02

Trưởng nhóm duyệt ngày 01/12/2026 trong PR #8.

- D2-01a/b: phiếu nhập mới yêu cầu nhà cung cấp `HOP_TAC` và mọi nguyên liệu `DANG_DUNG`. Từ chối toàn bộ phiếu nếu một điều kiện sai. Trạng thái mới chỉ áp dụng cho giao dịch mới, lịch sử phiếu và công thức vẫn tra cứu được.
- D2-02: Inventory và dashboard HR dùng ngưỡng mặc định 0 cho cặp chi nhánh–nguyên liệu do `fn_calculate_inventory` trả về mà chưa có dòng `TON`. Cảnh báo khi tồn cuối kỳ nhỏ hơn ngưỡng. Tồn bằng ngưỡng không cảnh báo. Đây là quy tắc hiển thị, không tạo dòng ngưỡng và không chặn bán.

Quy tắc thay toàn bộ công thức trước dòng bán đầu tiên và quy ước phân kỳ theo ngày tạo đơn đã được duyệt cho MVP ngày 02/12/2026. [Biên bản quyết định chung, mục 4 và 5](https://github.com/theanh-28/food-beverage-chain-management/pull/9#issuecomment-7345682516)

### Chuẩn bị migration

- Trước khi cấp migration, đối chiếu mã phiếu cũ với sequence, rà dòng bán thiếu công thức và trình phương án xử lý dữ liệu lịch sử. Kiểm tra thứ tự cài quyền HR, object Inventory, Sales/Analytics và thử khôi phục trên dữ liệu đại diện. Registry chờ nghiệm thu tích hợp.

## Kiểm thử tích hợp với Sales và HR thật

Chạy trên PostgreSQL thử nghiệm. Tạo worktree tạm từ commit Inventory cần kiểm tra, rồi lấy SQL Sales và HR đã review vào worktree đó. Các commit dưới đây là bộ phiên bản trưởng nhóm chốt ngày 02/12/2026. Đặt `DATABASE_URL` cho database thử nghiệm.

```sh
git worktree add --detach ../inventory-integration f481fb7
cd ../inventory-integration
git restore --source=43ea897 --worktree -- database/modules/sales app/api/operations.py
git restore --source=8277048 --worktree -- database/modules/hr_analytics
uv sync --locked --extra dev
uv run --locked pytest -q tests/test_inventory.py::test_inventory_sales_hr_end_to_end
```

Test dùng schema riêng, nạp hàm phân quyền HR thật và bật operation trong bộ nhớ của tiến trình test. Kịch bản kiểm tra quyền nhập hàng, trigger yêu cầu công thức qua API Sales, món có topping và giảm giá, doanh thu khi đã thanh toán và tồn kho trước/sau khi hoàn tất. Kết quả cảnh báo được đối chiếu với dashboard trên cùng chi nhánh, không giới hạn ngày.

Lần chạy ngày 02/12/2026 với bộ phiên bản trên đã qua test tích hợp ba module. Để chạy thêm cả bộ test của Sales và HR trong cùng worktree và database thử nghiệm:

```sh
git restore --source=43ea897 --worktree -- tests/test_sales_api_integration.py tests/test_sales_sql.py
git restore --source=8277048 --worktree -- tests/test_hr_analytics.py
uv run --locked python scripts/migrate.py
uv run --locked ruff check .
uv run --locked pytest -q
```

Kết quả: Ruff đạt, 57 test đạt, 1 cảnh báo thư viện TestClient. Kết quả này gồm cả các test riêng từng module; nghiệm thu 38 operation trên hệ thống tích hợp là bước riêng của nhóm.
