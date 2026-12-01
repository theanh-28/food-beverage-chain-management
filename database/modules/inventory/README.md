# Quản lý kho – issue #2

Nhánh `feat/sql-inventory` triển khai 14 operation trong Registry. Đề xuất DDL nằm ở `inventory_objects.sql`. Leader cấp số migration và duyệt trước khi bật các operation. Chạy `uv run pytest -q tests/test_inventory.py` với PostgreSQL theo hướng dẫn của kho. Test bật các operation trong Registry tạm thời và kiểm tra qua API thật.

## Danh mục, công thức và phiếu nhập

- Tạo hoặc cập nhật bằng mã. Thuộc tính bỏ qua giữ giá trị cũ. Trường nullable có thể xóa bằng JSON null. Giá bán mới áp dụng cho lần bán sau. Đơn giá chốt vẫn nằm ở dòng đơn.
- Tạo sản phẩm rồi khai báo công thức bằng danh sách các cặp nguyên liệu – định lượng. Mỗi lần lưu sẽ thay cả danh sách trong cùng transaction. Lỗi ở một dòng khôi phục công thức trước đó. Dòng bán yêu cầu sản phẩm có công thức, kể cả topping. Khi sản phẩm đã có dòng đơn, muốn đổi công thức hoặc đổi tên/size/loại thì tạo mã sản phẩm mới.
- Dùng trạng thái để ngừng sử dụng danh mục. Đơn vị nguyên liệu được giữ cố định sau khi dùng trong công thức, phiếu nhập hoặc ngưỡng tồn.
- Phiếu nhập gọi hàm HR `fn_check_employee_permission(employee_id, 'NHAP_HANG', branch_id, received_at)`. Mã quyền `NHAP_HANG` là đề xuất cần HR thống nhất. Khi quyền hợp lệ, header và toàn bộ dòng được lưu trong transaction của Executor. Sequence cấp mã PN, có thể bỏ số khi rollback. Múi giờ mặc định của thời điểm nhập là Việt Nam.

## Tồn và cảnh báo

Hàm `fn_calculate_inventory(p_branch text, date_from date, date_to date)` trả số nhập, số tiêu hao trong kỳ và số còn cuối kỳ, nhóm theo chi nhánh – nguyên liệu – đơn vị. NULL bỏ bộ lọc tương ứng. Ngưỡng tồn và các phát sinh nhập hoặc tiêu hao xác định các cặp cần báo cáo. Khi chưa đặt ngưỡng, màn hình kho dùng ngưỡng 0.

Tiêu hao bằng số lượng của **từng dòng** (gồm topping) nhân với định lượng công thức của mã sản phẩm. Chỉ lấy đơn ở trạng thái HOAN_TAT. Kỳ tính cả ngày đầu và cuối theo giờ Việt Nam. Schema hiện chỉ có thời điểm tạo đơn và thanh toán, vì vậy module dùng ngày tạo của đơn đã hoàn tất để phân kỳ tiêu hao. Leader cần duyệt quy ước này cho Analytics. Tồn cuối kỳ gồm cả lượng trước ngày đầu kỳ. Cảnh báo khi tồn nhỏ hơn ngưỡng.

Các hàm dùng chung và trigger cài một lần qua migration. File `tests/fixture.sql` chỉ dành cho schema kiểm thử và mô phỏng kết quả của HR.

## Quyết định còn chờ trong review #8

### R-01 — Mã ngừng sử dụng trên phiếu nhập mới

Hiện hàm tạo phiếu kiểm tra quyền HR và sự tồn tại của mã. Nhờ nhóm trưởng chọn **cho phép** hoặc **từ chối tạo phiếu** cho từng trường hợp dưới đây, giả sử các điều kiện khác đều hợp lệ.

| Trường hợp | Quyết định của nhóm trưởng |
|---|---|
| Nhà cung cấp đã chuyển sang `NGUNG_HOP_TAC`, mọi nguyên liệu vẫn đang dùng | Chờ chốt |
| Nhà cung cấp đang hợp tác, một dòng phiếu có nguyên liệu `NGUNG_DUNG` | Chờ chốt |

Quyết định áp dụng cho phiếu mới. Phiếu và công thức lịch sử vẫn cần tra cứu được sau khi đổi trạng thái.

### R-02 — Cảnh báo khi chưa đặt ngưỡng tồn

Ví dụ một chi nhánh còn **−3 g** nguyên liệu và chưa có dòng `TON` cho nguyên liệu đó. Màn hình kho hiện báo dưới ngưỡng 0, còn dashboard HR bỏ qua cặp chi nhánh và nguyên liệu này. Nhờ nhóm trưởng thống nhất với HR và chọn quy tắc cho cả hai màn hình.

- **A.** Dùng ngưỡng mặc định 0. Cả hai màn hình đều cảnh báo trong ví dụ trên.
- **B.** Chỉ cảnh báo khi đã đặt ngưỡng. Cả hai màn hình đều bỏ qua cảnh báo trong ví dụ trên.

**Quyết định của nhóm trưởng:** Chờ chọn A hoặc B. Khi đã chốt, đối chiếu hai màn hình với cùng chi nhánh và kỳ báo cáo cho ba trường hợp: tồn âm chưa đặt ngưỡng, tồn âm với ngưỡng 0 đã đặt và tồn đúng bằng ngưỡng.

### Chuẩn bị migration

- Trước khi cấp migration, đối chiếu mã phiếu cũ với sequence, rà dòng bán thiếu công thức và trình phương án xử lý dữ liệu lịch sử. Kiểm tra thứ tự cài quyền HR, object Inventory, Sales/Analytics và thử khôi phục trên dữ liệu đại diện. Registry chờ nghiệm thu tích hợp.
