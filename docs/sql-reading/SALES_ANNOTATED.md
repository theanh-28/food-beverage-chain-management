# Đọc SQL Sales

Nguồn bất biến: [`sales_objects.sql`](../../database/modules/sales/sales_objects.sql),
được cài bởi migration 004 tại baseline `a7e48572036d6b97e739fa56c8981e191b3713df`.
Đoạn trích bên dưới minh họa cơ chế, không phải SQL cài đặt khác. Truy vấn
thực thi nằm trong `database/modules/sales/{procedures,queries}`.

## `seq_sales_order_id`

Sequence cấp mã đơn khác với `so_phuc_vu`. Sequence có thể có khoảng trống
sau rollback; tính duy nhất mã đơn không phụ thuộc số phục vụ theo ngày.

## `fn_calculate_order_totals`

Đầu vào là mã đơn; kết quả trả về `merchandise_amount`, `actual_discount`, `amount_due`,
trạng thái thanh toán/đơn. Hàm đọc `don_hang`, `dong_don`, không ghi. Quy tắc B08
quy định cách giảm giá; B10 và B11 bảo vệ số tiền và trạng thái sau thanh toán.
Tổng tiền hàng là `sum(so_luong * don_gia_chot)`; giảm phần trăm làm tròn **hai
chữ số thập phân**, giảm số tiền được chặn bởi tiền hàng; phải trả không âm.
Các tổng suy diễn giữ kiểu `numeric`, không ép về `numeric(14,2)` của giá chốt
từng dòng, vì tổng nhiều dòng có thể lớn hơn miền của một giá đơn vị.

Đây là **phần thân CTE** của
[`fn_calculate_order_totals`](../../database/modules/sales/sales_objects.sql),
giữ lệnh SQL và thêm chú thích; chỉ hợp lệ trong phạm vi tham số `p_order_id`:

```sql
WITH order_data AS (
    SELECT d.loai_giam, d.gia_tri_giam, d.trang_thai_tt, d.trang_thai_don
    FROM don_hang d WHERE d.ma_don = p_order_id
),
subtotal AS (
    -- Cộng theo giá chốt của mọi dòng, kể cả topping.
    SELECT COALESCE(sum(x.so_luong::numeric * x.don_gia_chot), 0) AS amount
    FROM dong_don x WHERE x.ma_don = p_order_id
),
calculated AS (
    SELECT s.amount,
           CASE o.loai_giam
               WHEN 'PHAN_TRAM' THEN round(s.amount * o.gia_tri_giam / 100, 2)
               WHEN 'SO_TIEN' THEN least(s.amount, o.gia_tri_giam)
               ELSE 0::numeric
           END AS discount,
           o.trang_thai_tt, o.trang_thai_don
    FROM order_data o CROSS JOIN subtotal s
)
-- Tổng phải trả không âm; kết quả vẫn là numeric suy diễn.
SELECT amount, discount,
       greatest(amount - discount, 0),
       trang_thai_tt, trang_thai_don
FROM calculated;
```

## `fn_sales_require_permission`

Đầu vào là nhân viên, quyền, chi nhánh, thời điểm; kết quả `void`; đọc function HR
`fn_check_employee_permission`, không ghi (B02). Sales dùng đúng một nguồn
quyền/ca. Nếu HR trả `allowed=false`, raise lỗi nghiệp vụ với `reason_code`;
API ánh xạ lỗi nghiệp vụ thành phản hồi phù hợp.

## `fn_sales_validate_customer`

Đầu vào `customer jsonb`; kết quả `void`; không ghi (B09). Chỉ chấp nhận object
với `name`, `phone`, `delivery_address` kiểu string/null; tên tối đa 120,
điện thoại tối đa 20 ký tự. Không tự đặt định dạng số điện thoại hoặc độ dài
địa chỉ ngoài contract. Điều kiện ba trường bắt buộc của `GIAO_HANG` được
kiểm thêm trong tạo/cập nhật đơn.

## `fn_sales_create_draft`

Đầu vào chi nhánh, nhân viên, kênh và thông tin khách hàng; kết quả là mã đơn, số phục vụ,
trạng thái, thời điểm tạo; ghi `don_hang` (R6/B02/B09). Từ chối kênh lạ hoặc
giao hàng thiếu tên, điện thoại, địa chỉ không trắng; kênh còn lại không buộc
thông tin khách hàng. HR xác thực quyền SELL. Khóa tư vấn (advisory lock) theo chi nhánh/ngày bảo vệ phép cấp
`max(so_phuc_vu)+1`; unique index là lớp bảo vệ DDL. Thời điểm lấy **sau
khi có khóa**, vì yêu cầu có thể chờ qua nửa đêm hoặc sang ca khác. Mã đơn
dùng sequence độc lập, không được suy từ số phục vụ.

Đoạn trích từ
[`fn_sales_create_draft`](../../database/modules/sales/sales_objects.sql),
giữ thứ tự các lệnh khóa/cấp số, thêm chú thích; cần đọc trong phạm vi function:

```sql
-- Nếu chờ qua nửa đêm, thử lại với ngày và khóa của ngày mới.
LOOP
    v_now := clock_timestamp();
    v_local_date := (v_now AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;
    PERFORM pg_advisory_xact_lock(
        hashtext(p_branch_id), v_local_date - DATE '2000-01-01'
    );
    v_now := clock_timestamp();
    EXIT WHEN (v_now AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = v_local_date;
END LOOP;
-- Kiểm ca với thời điểm sau khóa, rồi cấp số trong cùng transaction.
PERFORM fn_sales_require_permission(p_employee_id, 'SELL', p_branch_id, v_now);
SELECT COALESCE(max(d.so_phuc_vu),0)+1 INTO v_service
FROM don_hang d
WHERE d.ma_cn = p_branch_id
  AND (d.thoi_diem_tao AT TIME ZONE 'Asia/Ho_Chi_Minh')::date = v_local_date;
```

## `fn_sales_add_line`

Đầu vào là mã đơn, sản phẩm, số lượng, dòng cha tùy chọn, ghi chú; kết quả là dòng mới;
ghi `dong_don` (R7/B06/B11). Khóa đơn `FOR UPDATE` trước, sau đó sản phẩm
`FOR SHARE` để phối hợp với thay đổi danh mục/công thức. Chỉ sửa đơn `NHAP`
chưa trả. Đồ uống có lượng 1 và không có cha; ăn vặt không là topping;
topping phải gắn trực tiếp vào đồ uống trong cùng đơn. Lưu `gia_ban` hiện
tại vào `don_gia_chot`; trigger Inventory còn kiểm công thức tồn tại.

## `fn_sales_update_line`

Đầu vào là mã đơn, số dòng, lượng/ghi chú; kết quả là dòng; ghi `dong_don` (R7/B06/B11).
Khóa đơn rồi dòng; từ chối ngoài `NHAP` chưa trả, lượng không dương và đồ
uống có lượng khác 1. Không đổi sản phẩm, dòng cha hay giá chốt. `COALESCE`
giữ lượng/ghi chú cũ khi tham số tương ứng `NULL`.

## `fn_sales_delete_line`

Đầu vào là mã đơn, số dòng; kết quả là mã/số dòng và `deleted`; xóa `dong_don`
(R7/B06/B11). Chỉ xóa ở đơn nháp chưa trả. Nếu đồ uống còn topping con,
function từ chối; xóa topping trước để không phá FK và quan hệ nghiệp vụ.

## `fn_sales_update_order`

Đầu vào là mã đơn, kênh, loại/giá trị giảm và customer tùy chọn; kết quả là kênh,
giảm thực tế, phải trả; ghi `don_hang` (R6/R8/R10, B08–B11). Khóa đơn trước
khi xét trạng thái. Từ chối sửa đơn đã thanh toán, hoàn tất hoặc hủy; chỉ
đổi kênh khi `NHAP`. Tham số `NULL` giữ trường tương ứng, riêng JSON customer
không NULL được kiểm và ghi các trường của object; chuyển sang `GIAO_HANG`
phải có đủ thông tin sau cập nhật. Phần trăm không vượt 100; `KHONG_GIAM`
đòi giá trị 0. Tổng trả lấy từ function chung.

## `fn_sales_confirm_order`

Đầu vào là mã đơn, nhân viên; kết quả là trạng thái, thời điểm xác nhận và các tổng;
ghi `don_hang`, `dong_don` (R7/R9/R10, B02/B06–B11). Khóa đơn, lấy thời điểm
thực và kiểm SELL. Chỉ xác nhận đơn `NHAP` chưa trả có ít nhất một món chính.
Cập nhật giá chốt của mọi dòng theo giá danh mục tại thời điểm xác nhận rồi
chuyển `DA_XAC_NHAN`; từ đây các operation dòng nháp bị từ chối.

Đoạn trích từ
[`fn_sales_confirm_order`](../../database/modules/sales/sales_objects.sql)
cho thấy hàm kiểm có món chính trước khi chốt lại giá từng dòng. Các biến
`d`, `v_now` và `p_order_id` thuộc phạm vi hàm gốc:

```sql
-- Topping không thay thế yêu cầu có ít nhất một đồ uống hoặc món ăn vặt.
IF NOT EXISTS(SELECT 1 FROM dong_don dd JOIN san_pham sp ON sp.ma_sp=dd.ma_sp
              WHERE dd.ma_don=p_order_id AND sp.loai_sp IN ('DO_UONG','DO_AN_VAT')) THEN
    RAISE EXCEPTION 'Đơn phải có ít nhất một món chính';
END IF;
-- Đọc giá danh mục tại lúc xác nhận và ghi vào giá chốt của từng dòng.
UPDATE dong_don dd SET don_gia_chot=sp.gia_ban
FROM san_pham sp WHERE dd.ma_sp=sp.ma_sp AND dd.ma_don=p_order_id;
UPDATE don_hang SET trang_thai_don='DA_XAC_NHAN' WHERE ma_don=p_order_id;
```

## `fn_sales_pay_order`

Đầu vào là mã đơn, phương thức, mã tham chiếu; kết quả là trạng thái, thời điểm, phải
trả; ghi `don_hang` (R9/R10, B10/B11). `FOR UPDATE` trên hàng đơn tuần tự
hóa hai yêu cầu thanh toán: yêu cầu sau đợi, đọc trạng thái đã trả rồi bị
từ chối. Chỉ đơn `DA_XAC_NHAN`/`CHUA_THANH_TOAN` được trả. Chuyển khoản
cần mã tham chiếu có nội dung; tiền mặt không bắt buộc. Timestamp lấy sau
khóa, báo cáo doanh thu dùng **ngày thanh toán** chứ không dùng ngày tạo.

Đoạn trích từ
[`fn_sales_pay_order`](../../database/modules/sales/sales_objects.sql),
giữ lệnh kiểm trạng thái sau khóa, thêm chú thích:

```sql
-- Khóa hàng là điều kiện để phép kiểm trạng thái và ghi thanh toán nguyên tử.
SELECT * INTO d FROM don_hang WHERE ma_don = p_order_id FOR UPDATE;
IF d.trang_thai_don <> 'DA_XAC_NHAN'
   OR d.trang_thai_tt <> 'CHUA_THANH_TOAN' THEN
    RAISE EXCEPTION 'Đơn phải ở DA_XAC_NHAN và chưa thanh toán';
END IF;
```

Đoạn trích tiếp theo của cùng hàm cho thấy thời điểm thanh toán được lấy sau
khi giữ khóa. Tổng phải trả dùng hàm chung, sau đó ghi thông tin thanh toán
vào đúng một hàng đơn trong cùng giao dịch:

```sql
-- Giá trị v_now được gán bằng clock_timestamp() sau SELECT ... FOR UPDATE.
SELECT * INTO totals FROM fn_calculate_order_totals(p_order_id);
UPDATE don_hang SET phuong_thuc_tt=p_payment_method,ma_tham_chieu=p_reference,
    thoi_diem_tt=v_now,trang_thai_tt='DA_THANH_TOAN'
WHERE ma_don=p_order_id;
```

## `fn_sales_change_status`

Đầu vào là mã đơn, trạng thái đích, nhân viên; kết quả là trạng thái đơn/thanh toán;
ghi `don_hang`. Hàm thực hiện việc chuyển trạng thái đơn hàng theo yêu cầu R10.
Một số bước chuyển phụ thuộc vào kết quả thanh toán thuộc yêu cầu R9. Quy tắc B10
quy định đơn phải được xác nhận và thanh toán trước khi chuyển sang chế biến hoặc
hoàn tất; quy tắc B11 bảo toàn đơn đã thanh toán bằng cách không cho phép hủy khi
hệ thống chưa có chức năng hoàn tiền. Khóa đơn, kiểm quyền SELL rồi áp dụng quy
tắc chuyển trạng thái:
`DA_XAC_NHAN` đã trả → `DANG_CHE_BIEN` → `HOAN_TAT`; `NHAP` hoặc
`DA_XAC_NHAN` **chưa trả** → `HUY`. Từ chối trạng thái đích khác ba giá trị đó hoặc chuyển sai bước.

Đoạn trích trong
[`fn_sales_change_status`](../../database/modules/sales/sales_objects.sql)
cho thấy việc kiểm trạng thái đích diễn ra sau khi khóa hàng đơn; các nhánh
`IF` tương ứng ba bước hợp lệ:

```sql
-- Khóa cấp dòng để hai thao tác chuyển trạng thái không cùng đọc trạng thái cũ.
SELECT * INTO d FROM don_hang WHERE ma_don=p_order_id FOR UPDATE;
IF NOT FOUND THEN RAISE EXCEPTION 'Không tìm thấy đơn hàng'; END IF;
v_now := clock_timestamp();
PERFORM fn_sales_require_permission(p_employee_id,'SELL',d.ma_cn,v_now);
IF p_status NOT IN ('DANG_CHE_BIEN','HOAN_TAT','HUY') THEN
    RAISE EXCEPTION 'Trạng thái đích không hợp lệ';
END IF;
-- Các điều kiện chi tiết của ba nhánh nằm ngay sau đoạn trích trong mã gốc.
```
