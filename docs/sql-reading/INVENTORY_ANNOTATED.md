# Đọc SQL Inventory

Nguồn bất biến: [`inventory_objects.sql`](../../database/modules/inventory/inventory_objects.sql),
được cài bởi migration 004 tại baseline `a7e48572036d6b97e739fa56c8981e191b3713df`.
Các đoạn trích giải thích mã nguồn, không dùng làm migration. Truy vấn thực thi
nằm trong `database/modules/inventory/{procedures,queries}`.

## `fn_inventory_check_amount`

Đầu vào `amount numeric`, số chữ số thập phân; kết quả `void`; không ghi. Kiểm
miền `numeric(14,2)` hoặc `numeric(14,3)` trước khi ép vào cột, tính cả việc
PostgreSQL làm tròn đến scale của cột. Từ chối phần nguyên vượt giới hạn.

## `fn_inventory_validate`

Đầu vào JSONB, danh sách trường và trường kiểu numeric; kết quả `void`; không ghi. Chặn
object sai kiểu, trường ngoài contract, chuỗi vượt chiều dài cột và numeric quá
miền. Các hàm lưu danh mục gọi trước khi `jsonb_populate_record`.

## `vw_inventory_product`

View đọc `san_pham`, đổi tên cột theo Registry (`product_id`, `price`, `type`,
`status`...). Giá giữ kiểu numeric của bảng gốc.

## `fn_inventory_save_product`

Đầu vào JSON sản phẩm; kết quả `vw_inventory_product`; ghi `san_pham` (R5,
B05/B11/B13). Advisory lock theo mã sản phẩm tuần tự hóa cả trường hợp tạo mới;
`FOR UPDATE` hàng cũ. Trường vắng giữ giá trị cũ, JSON null xóa nếu cột cho
phép. Khi sản phẩm đã có `dong_don`, từ chối đổi tên/kích cỡ/loại; từ chối giá
âm hoặc dữ liệu ngoài miền. Giá danh mục có thể đổi, còn giá chốt dòng bán
được giữ riêng.

## `vw_inventory_ingredient`

View đọc `nguyen_lieu`, đổi mã, tên, đơn vị, bảo quản và trạng thái sang
contract. Đơn vị theo từng nguyên liệu phải đi cùng mọi số lượng tồn.

## `fn_inventory_save_ingredient`

Đầu vào JSON nguyên liệu; kết quả `vw_inventory_ingredient`; ghi `nguyen_lieu`
(R11/B11–B13). Kiểm tra kiểu/độ dài, khóa theo mã và hàng hiện hữu; cập nhật
một phần giữ trường không được truyền vào. Từ chối đổi **đơn vị** sau khi nguyên liệu đã có chi tiết
nhập, công thức hoặc ngưỡng tồn; mã là định danh dùng để tìm hàng khi lưu.

## `vw_inventory_supplier`

View đọc `nha_cung_cap` và đổi tên cột theo contract. Email có thể NULL;
trạng thái quyết định nhà cung cấp có được dùng cho phiếu mới hay không.

## `fn_inventory_save_supplier`

Đầu vào JSON nhà cung cấp; kết quả `vw_inventory_supplier`; ghi `nha_cung_cap`
(R13/B11). Kiểm tra trường/kiểu/độ dài, khóa mã và hàng cũ, áp dụng cập nhật
một phần. Phiếu cũ vẫn tham chiếu nhà cung cấp khi danh mục đổi trạng thái.

## `fn_inventory_lines`

Đầu vào mảng JSON dòng và cờ `for_receipt`; kết quả là các hàng
`ingredient_id, quantity, unit_price`. Dùng chung cho công thức và phiếu nhập;
chỉ phiếu nhập cần `unit_price`. Từ chối mảng rỗng, dòng thiếu mã, lượng không
dương hoặc đơn giá nhập âm. PK ghép của bảng đích từ chối nguyên liệu trùng.

## `fn_inventory_save_recipe`

Đầu vào là mã sản phẩm và toàn bộ dòng công thức; kết quả trả về gồm mã,
số dòng và `updated`; ghi `cong_thuc` (yêu cầu R12, quy tắc B05/B07/B13).
Hàm sửa công thức khóa dòng `san_pham` bằng `FOR UPDATE` **trước** khi kiểm
lịch sử bán. Hàm thêm dòng bán lấy `FOR SHARE` trên sản phẩm; trigger kiểm
công thức lấy `FOR KEY SHARE`. Cả hai chế độ khóa đều xung đột với `FOR UPDATE`,
nên giao dịch đến sau phải chờ. Sau khi lấy khóa, hàm kiểm lại việc sản phẩm
đã phát sinh `dong_don` chưa: nếu có thì từ chối thay công thức; nếu chưa thì
xóa tập cũ và chèn tập mới trong cùng giao dịch. Thao tác thêm dòng bán cũng
kiểm điều kiện sau khi được cấp khóa, tránh tranh chấp ở lần bán đầu tiên.

Đoạn trích có chú thích từ
[`fn_inventory_save_recipe`](../../database/modules/inventory/inventory_objects.sql):

```sql
-- Khóa trước, kiểm lịch sử bán sau khi được cấp khóa.
PERFORM FROM san_pham WHERE ma_sp = p_product FOR UPDATE;
IF EXISTS (SELECT FROM dong_don WHERE ma_sp = p_product) THEN
    RAISE EXCEPTION 'Sản phẩm đã có dòng đơn, cần tạo mã mới để thay công thức';
END IF;
DELETE FROM cong_thuc WHERE ma_sp = p_product;
INSERT INTO cong_thuc(ma_sp, ma_nl, dinh_luong)
SELECT p_product, ingredient_id, quantity
FROM fn_inventory_lines(items, false);
```

## `fn_inventory_require_recipe`

Trigger function đọc `san_pham` bằng `FOR KEY SHARE`, kiểm sản phẩm sắp bán
có ít nhất một dòng `cong_thuc`, từ chối nếu không có. Khóa này phối hợp với
`FOR UPDATE` của việc sửa công thức, bảo vệ điều kiện toàn vẹn khi thực thi đồng thời.

Phần thân của
[`fn_inventory_require_recipe`](../../database/modules/inventory/inventory_objects.sql)
cho thấy điều kiện được kiểm sau khi có khóa trên sản phẩm:

```sql
-- Chờ giao dịch đang sửa công thức của cùng sản phẩm hoàn tất.
PERFORM FROM san_pham WHERE ma_sp = NEW.ma_sp FOR KEY SHARE;
IF NOT EXISTS (SELECT FROM cong_thuc WHERE ma_sp = NEW.ma_sp) THEN
    RAISE EXCEPTION 'Sản phẩm chưa có công thức: %', NEW.ma_sp;
END IF;
RETURN NEW;
```

## `trg_inventory_require_recipe`

`BEFORE INSERT OR UPDATE OF ma_sp ON dong_don FOR EACH ROW`: gọi function
trên cho từng dòng bán. Trigger kiểm công thức ở thời điểm SQL ghi dòng, kể
cả khi lời gọi không đi qua API thông thường.

## `vw_inventory_receipt`

View đọc thông tin chung `phieu_nhap`, đổi `so_phieu`, thời điểm, nhà cung cấp, chi
nhánh, nhân viên và ghi chú sang tên contract.

## `vw_inventory_receipt_lines`

View nhóm `chi_tiet_nhap` theo phiếu, trả số dòng và mảng JSONB sắp theo mã
nguyên liệu. Số lượng/đơn giá là dữ liệu đã chốt tại thời điểm nhập.

## `seq_inventory_receipt`

Sequence cấp mã phiếu `PN...`; `nextval` không hoàn tác cùng giao dịch.
Thông tin chung và các dòng được hoàn tác nguyên tử, nhưng số sequence có thể có khoảng trống.
Không dùng khoảng trống làm bằng chứng mất phiếu.

## `fn_inventory_create_receipt`

Đầu vào JSON thông tin chung và mảng dòng; kết quả gồm mã, thời điểm, số dòng và JSON dòng;
ghi `phieu_nhap`, `chi_tiet_nhap` (R13/R14, B02/B05/B12). `SET timezone =
'Asia/Ho_Chi_Minh'` diễn giải đầu vào không có múi giờ theo giờ nghiệp vụ; frontend
gửi chuỗi ISO có `+07:00`. Gọi HR kiểm quyền `NHAP_HANG` tại đúng thời điểm nhập.
Khóa nhà cung cấp `FOR SHARE`, rồi các nguyên liệu **theo thứ tự mã** để giữ
trạng thái danh mục ổn định và giảm nguy cơ khóa chết (deadlock). Từ chối NCC ngừng hợp tác,
nguyên liệu ngừng dùng, nhân viên sai quyền/ca, thời điểm sai hoặc dòng lỗi.

Toàn bộ thao tác nằm trong một lần gọi function của một giao dịch. Đoạn
trích cuối từ
[`fn_inventory_create_receipt`](../../database/modules/inventory/inventory_objects.sql)
cho thấy mã được cấp bằng sequence, hàng `phieu_nhap` được ghi trước các
`chi_tiet_nhap`; nếu một dòng lỗi, hai bảng đều bị hoàn tác:

```sql
-- Sequence có thể bỏ qua số sau khi giao dịch bị hoàn tác.
LOOP
    new_id := 'PN' || nextval('seq_inventory_receipt');
    INSERT INTO phieu_nhap(so_phieu, thoi_diem_nhap, ma_ncc, ma_cn, ma_nv_nhan, ghi_chu_nhap)
    VALUES(new_id, moment, data->>'supplier_id', data->>'branch_id', data->>'employee_id', data->>'note')
    ON CONFLICT (so_phieu) DO NOTHING;
    EXIT WHEN FOUND;
END LOOP;
INSERT INTO chi_tiet_nhap(so_phieu, ma_nl, so_luong_nhap, don_gia_nhap)
SELECT new_id, l.ingredient_id, l.quantity, l.unit_price FROM fn_inventory_lines(items, true) l;
```

Đoạn trích từ
[`fn_inventory_create_receipt`](../../database/modules/inventory/inventory_objects.sql)
chỉ hiển thị bước kiểm quyền và ghi dòng; `moment` và `new_id` được xác định
ở các bước trước trong cùng hàm:

```sql
-- Kiểm quyền theo thời điểm của phiếu, không theo thời điểm yêu cầu đến API.
SELECT * INTO STRICT permit FROM fn_check_employee_permission(
    data->>'employee_id', 'NHAP_HANG', data->>'branch_id', moment
);
-- Header và mọi dòng cùng transaction; một dòng lỗi làm rollback toàn phiếu.
INSERT INTO chi_tiet_nhap(so_phieu, ma_nl, so_luong_nhap, don_gia_nhap)
SELECT new_id, l.ingredient_id, l.quantity, l.unit_price
FROM fn_inventory_lines(items, true) l;
```

## `fn_calculate_inventory`

Đầu vào chi nhánh, `date_from`, `date_to` tùy chọn; kết quả theo **chi nhánh,
nguyên liệu, đơn vị**: nhập, tiêu hao kỳ và tồn cuối kỳ (R15/B07/B13).
Đọc phiếu/chi tiết nhập, đơn `HOAN_TAT`/dòng bán/công thức và bảng `ton`.
`UNION ALL` giữ mọi phát sinh, kể cả topping vì chúng cũng là `dong_don`.
Ngày nhập theo `thoi_diem_nhap`; ngày tiêu hao theo **ngày tạo đơn** tại Việt
Nam khi đơn đã hoàn tất. `date_from` lọc phát sinh trong kỳ nhưng không cắt
số dư trước kỳ khỏi tồn cuối; `date_to` giới hạn toàn bộ phát sinh.

Đoạn trích nguyên văn có bổ sung chú thích từ phần thân
[`fn_calculate_inventory`](../../database/modules/inventory/inventory_objects.sql).
Nó nằm trong CTE `movements`; `p_branch` là tham số của hàm:

```sql
-- Tiêu hao mọi dòng của đơn hoàn tất, bao gồm topping.
SELECT o.ma_cn, c.ma_nl, (o.thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,
       0, d.so_luong * c.dinh_luong
FROM don_hang o JOIN dong_don d USING (ma_don) JOIN cong_thuc c USING (ma_sp)
WHERE o.trang_thai_don = 'HOAN_TAT' AND (p_branch IS NULL OR o.ma_cn = p_branch)
```

Trong phép tổng hợp phía sau, `date_from` chỉ giới hạn hai số phát sinh kỳ;
`remaining` vẫn cộng toàn bộ phát sinh trước `date_to` để giữ số dư trước kỳ:

```sql
-- Ba biểu thức này có ý nghĩa kỳ thống kê khác nhau.
coalesce(sum(incoming) FILTER (WHERE date_from IS NULL OR day >= date_from), 0),
coalesce(sum(outgoing) FILTER (WHERE date_from IS NULL OR day >= date_from), 0),
sum(incoming - outgoing)
```

## `vw_inventory_stock`

View đọc `fn_calculate_inventory(NULL,NULL,NULL)`, nối `ton` để lấy ngưỡng.
Không có cấu hình thì `coalesce(nguong_toi_thieu, 0)`; cảnh báo khi tồn
**nhỏ hơn** ngưỡng. Đây là cùng nguồn số liệu cho danh sách tồn, cảnh báo và
Analytics; bảng `ton` không lưu số lượng tồn suy diễn.

## `fn_inventory_set_threshold`

Đầu vào chi nhánh, nguyên liệu, ngưỡng; kết quả là cặp mã và ngưỡng; ghi `ton`
(R15/B05). Kiểm `numeric(14,3)`, mã tối đa 20 ký tự và ngưỡng không âm;
`INSERT ... ON CONFLICT (ma_cn, ma_nl) DO UPDATE` cấu hình một ngưỡng cho mỗi
cặp chi nhánh–nguyên liệu.
