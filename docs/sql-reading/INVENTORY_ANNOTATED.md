# Đọc SQL Inventory

Nguồn bất biến: [`inventory_objects.sql`](../../database/modules/inventory/inventory_objects.sql),
được cài bởi migration 004 tại baseline `a7e48572036d6b97e739fa56c8981e191b3713df`.
Các đoạn trích chỉ giải thích source, không dùng làm migration. Operation runtime
nằm trong `database/modules/inventory/{procedures,queries}`.

## `fn_inventory_check_amount`

Input `amount numeric`, số chữ số thập phân; output `void`; không ghi. Kiểm
miền `numeric(14,2)` hoặc `numeric(14,3)` trước khi ép vào cột, tính cả việc
PostgreSQL làm tròn đến scale của cột. Từ chối phần nguyên vượt giới hạn.

## `fn_inventory_validate`

Input JSONB, danh sách key và key numeric; output `void`; không ghi. Chặn
object sai kiểu, key ngoài contract, chuỗi vượt chiều dài cột và numeric quá
miền. Các hàm lưu danh mục gọi trước khi `jsonb_populate_record`.

## `vw_inventory_product`

View đọc `san_pham`, đổi tên cột theo Registry (`product_id`, `price`, `type`,
`status`...). Giá giữ kiểu numeric của bảng gốc.

## `fn_inventory_save_product`

Input JSON sản phẩm; output `vw_inventory_product`; ghi `san_pham` (R5,
B05/B11/B13). Advisory lock theo mã sản phẩm tuần tự hóa cả trường hợp tạo mới;
`FOR UPDATE` hàng cũ. Trường vắng giữ giá trị cũ, JSON null xóa nếu cột cho
phép. Khi sản phẩm đã có `dong_don`, từ chối đổi tên/kích cỡ/loại; từ chối giá
âm hoặc dữ liệu ngoài miền. Giá danh mục có thể đổi, còn giá chốt dòng bán
được giữ riêng.

## `vw_inventory_ingredient`

View đọc `nguyen_lieu`, đổi mã, tên, đơn vị, bảo quản và trạng thái sang
contract. Đơn vị theo từng nguyên liệu phải đi cùng mọi số lượng tồn.

## `fn_inventory_save_ingredient`

Input JSON nguyên liệu; output `vw_inventory_ingredient`; ghi `nguyen_lieu`
(R11/B11–B13). Validate kiểu/độ dài, khóa theo mã và hàng hiện hữu; partial
update giữ key vắng. Từ chối đổi **đơn vị** sau khi nguyên liệu đã có chi tiết
nhập, công thức hoặc ngưỡng tồn; mã là định danh dùng để tìm hàng khi lưu.

## `vw_inventory_supplier`

View đọc `nha_cung_cap` và đổi tên cột theo contract. Email có thể NULL;
trạng thái quyết định nhà cung cấp có được dùng cho phiếu mới hay không.

## `fn_inventory_save_supplier`

Input JSON nhà cung cấp; output `vw_inventory_supplier`; ghi `nha_cung_cap`
(R13/B11). Validate key/kiểu/độ dài, khóa mã và hàng cũ, áp dụng partial
update. Phiếu cũ vẫn tham chiếu nhà cung cấp khi danh mục đổi trạng thái.

## `fn_inventory_lines`

Input mảng JSON dòng và cờ `for_receipt`; output các hàng
`ingredient_id, quantity, unit_price`. Dùng chung cho công thức và phiếu nhập;
chỉ phiếu nhập cần `unit_price`. Từ chối mảng rỗng, dòng thiếu mã, lượng không
dương hoặc đơn giá nhập âm. PK ghép của bảng đích từ chối nguyên liệu trùng.

## `fn_inventory_save_recipe`

Input mã sản phẩm và toàn bộ dòng công thức; output mã, số dòng, `updated`;
ghi `cong_thuc` (R12/B05/B07/B13). Khóa sản phẩm `FOR UPDATE` trước khi kiểm
lịch sử bán. Nếu đã có `dong_don`, từ chối thay công thức; ngược lại xóa tập
cũ và chèn toàn bộ tập mới trong **một transaction**. Sales giữ khóa tương
thích đối nghịch khi thêm dòng, nên không thấy công thức dở dang.

```sql
-- Kiểm sau khi đã có khóa, tránh race với lần bán đầu tiên.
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
`FOR UPDATE` của việc sửa công thức, bảo vệ invariant trong cạnh tranh.

## `trg_inventory_require_recipe`

`BEFORE INSERT OR UPDATE OF ma_sp ON dong_don FOR EACH ROW`: gọi function
trên cho từng dòng bán. Trigger kiểm công thức ở thời điểm SQL ghi dòng, kể
cả khi caller không đi qua API thông thường.

## `vw_inventory_receipt`

View đọc header `phieu_nhap`, đổi `so_phieu`, thời điểm, nhà cung cấp, chi
nhánh, nhân viên và ghi chú sang tên contract.

## `vw_inventory_receipt_lines`

View nhóm `chi_tiet_nhap` theo phiếu, trả số dòng và mảng JSONB sắp theo mã
nguyên liệu. Số lượng/đơn giá là dữ liệu đã chốt tại thời điểm nhập.

## `seq_inventory_receipt`

Sequence cấp mã phiếu `PN...`; `nextval` không rollback cùng transaction.
Header và lines rollback nguyên tử, nhưng số sequence có thể có khoảng trống.
Không dùng khoảng trống làm bằng chứng mất phiếu.

## `fn_inventory_create_receipt`

Input JSON header và mảng dòng; output mã, thời điểm, số dòng và JSON dòng;
ghi `phieu_nhap`, `chi_tiet_nhap` (R13/R14, B02/B05/B12). `SET timezone =
'Asia/Ho_Chi_Minh'` diễn giải input không offset theo giờ nghiệp vụ; frontend
gửi ISO có `+07:00`. Gọi HR kiểm quyền `NHAP_HANG` tại đúng thời điểm nhập.
Khóa nhà cung cấp `FOR SHARE`, rồi các nguyên liệu **theo thứ tự mã** để giữ
trạng thái danh mục ổn định và giảm deadlock. Từ chối NCC ngừng hợp tác,
nguyên liệu ngừng dùng, nhân viên sai quyền/ca, thời điểm sai hoặc dòng lỗi.

```sql
-- Kiểm quyền theo thời điểm của phiếu, không theo thời điểm request đến API.
SELECT * INTO STRICT permit FROM fn_check_employee_permission(
    data->>'employee_id', 'NHAP_HANG', data->>'branch_id', moment
);
-- Header và mọi dòng cùng transaction; một dòng lỗi làm rollback toàn phiếu.
INSERT INTO chi_tiet_nhap(so_phieu, ma_nl, so_luong_nhap, don_gia_nhap)
SELECT new_id, l.ingredient_id, l.quantity, l.unit_price
FROM fn_inventory_lines(items, true) l;
```

## `fn_calculate_inventory`

Input chi nhánh, `date_from`, `date_to` tùy chọn; output theo **chi nhánh,
nguyên liệu, đơn vị**: nhập, tiêu hao kỳ và tồn cuối kỳ (R15/B07/B13).
Đọc phiếu/chi tiết nhập, đơn `HOAN_TAT`/dòng bán/công thức và bảng `ton`.
`UNION ALL` giữ mọi phát sinh, kể cả topping vì chúng cũng là `dong_don`.
Ngày nhập theo `thoi_diem_nhap`; ngày tiêu hao theo **ngày tạo đơn** tại Việt
Nam khi đơn đã hoàn tất. `date_from` lọc phát sinh trong kỳ nhưng không cắt
số dư trước kỳ khỏi tồn cuối; `date_to` giới hạn toàn bộ phát sinh.

```sql
-- Tiêu hao mọi dòng của đơn hoàn tất, bao gồm topping.
SELECT o.ma_cn, c.ma_nl,
       (o.thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS day,
       0 AS incoming, d.so_luong * c.dinh_luong AS outgoing
FROM don_hang o
JOIN dong_don d USING (ma_don)
JOIN cong_thuc c USING (ma_sp)
WHERE o.trang_thai_don = 'HOAN_TAT';
```

## `vw_inventory_stock`

View đọc `fn_calculate_inventory(NULL,NULL,NULL)`, nối `ton` để lấy ngưỡng.
Không có cấu hình thì `coalesce(nguong_toi_thieu, 0)`; cảnh báo khi tồn
**nhỏ hơn** ngưỡng. Đây là cùng nguồn số liệu cho danh sách tồn, cảnh báo và
Analytics; bảng `ton` không lưu số lượng tồn suy diễn.

## `fn_inventory_set_threshold`

Input chi nhánh, nguyên liệu, ngưỡng; output cặp mã và ngưỡng; ghi `ton`
(R15/B05). Kiểm `numeric(14,3)`, mã tối đa 20 ký tự và ngưỡng không âm;
`INSERT ... ON CONFLICT (ma_cn, ma_nl) DO UPDATE` cấu hình một ngưỡng cho mỗi
cặp chi nhánh–nguyên liệu.
