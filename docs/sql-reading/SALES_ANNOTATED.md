# Đọc SQL Sales

Nguồn bất biến: [`sales_objects.sql`](../../database/modules/sales/sales_objects.sql),
được cài bởi migration 004 tại baseline `a7e48572036d6b97e739fa56c8981e191b3713df`.
Đoạn trích bên dưới minh họa cơ chế, không phải SQL cài đặt khác. Operation
runtime nằm trong `database/modules/sales/{procedures,queries}`.

## `seq_sales_order_id`

Sequence cấp mã đơn khác với `so_phuc_vu`. Sequence có thể có khoảng trống
sau rollback; tính duy nhất mã đơn không phụ thuộc số phục vụ theo ngày.

## `fn_calculate_order_totals`

Input mã đơn; output `merchandise_amount`, `actual_discount`, `amount_due`,
trạng thái thanh toán/đơn. Đọc `don_hang`, `dong_don`, không ghi (B08/B10/B11).
Tổng tiền hàng là `sum(so_luong * don_gia_chot)`; giảm phần trăm làm tròn **hai
chữ số thập phân**, giảm số tiền được chặn bởi tiền hàng; phải trả không âm.
Các tổng suy diễn giữ kiểu `numeric`, không ép về `numeric(14,2)` của giá chốt
từng dòng, vì tổng nhiều dòng có thể lớn hơn miền của một giá đơn vị.

```sql
-- Giá chốt phản ánh giao dịch, không dùng giá danh mục hiện tại.
SELECT COALESCE(sum(x.so_luong::numeric * x.don_gia_chot), 0) AS amount
FROM dong_don x WHERE x.ma_don = p_order_id;

-- CASE thật trong hàm còn xử lý loại KHONG_GIAM.
CASE o.loai_giam
    WHEN 'PHAN_TRAM' THEN round(s.amount * o.gia_tri_giam / 100, 2)
    WHEN 'SO_TIEN' THEN least(s.amount, o.gia_tri_giam)
    ELSE 0::numeric
END AS discount;
```

## `fn_sales_require_permission`

Input nhân viên, quyền, chi nhánh, thời điểm; output `void`; đọc function HR
`fn_check_employee_permission`, không ghi (B02). Sales dùng đúng một nguồn
quyền/ca. Nếu HR trả `allowed=false`, raise lỗi nghiệp vụ với `reason_code`;
API ánh xạ lỗi nghiệp vụ thành phản hồi phù hợp.

## `fn_sales_validate_customer`

Input `customer jsonb`; output `void`; không ghi (B09). Chỉ chấp nhận object
với `name`, `phone`, `delivery_address` kiểu string/null; tên tối đa 120,
điện thoại tối đa 20 ký tự. Không tự đặt định dạng số điện thoại hoặc độ dài
địa chỉ ngoài contract. Điều kiện ba trường bắt buộc của `GIAO_HANG` được
kiểm thêm trong tạo/cập nhật đơn.

## `fn_sales_create_draft`

Input chi nhánh, nhân viên, kênh và customer; output mã đơn, số phục vụ,
trạng thái, thời điểm tạo; ghi `don_hang` (R6/B02/B09). Từ chối kênh lạ hoặc
giao hàng thiếu tên, điện thoại, địa chỉ không trắng; kênh còn lại không buộc
customer. HR xác thực SELL. Advisory lock theo chi nhánh/ngày bảo vệ phép cấp
`max(so_phuc_vu)+1`; unique index là lớp bảo vệ DDL. Timestamp lấy **sau
khi có lock**, vì request có thể chờ qua nửa đêm hoặc sang ca khác. Mã đơn
dùng sequence độc lập, không được suy từ số phục vụ.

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

Input mã đơn, sản phẩm, số lượng, dòng cha tùy chọn, ghi chú; output dòng mới;
ghi `dong_don` (R7/B06/B11). Khóa đơn `FOR UPDATE` trước, sau đó sản phẩm
`FOR SHARE` để phối hợp với thay đổi danh mục/công thức. Chỉ sửa đơn `NHAP`
chưa trả. Đồ uống có lượng 1 và không có cha; ăn vặt không là topping;
topping phải gắn trực tiếp vào đồ uống trong cùng đơn. Lưu `gia_ban` hiện
tại vào `don_gia_chot`; trigger Inventory còn kiểm công thức tồn tại.

## `fn_sales_update_line`

Input mã đơn, số dòng, lượng/ghi chú; output dòng; ghi `dong_don` (R7/B06/B11).
Khóa đơn rồi dòng; từ chối ngoài `NHAP` chưa trả, lượng không dương và đồ
uống có lượng khác 1. Không đổi sản phẩm, dòng cha hay giá chốt. `COALESCE`
giữ lượng/ghi chú cũ khi tham số tương ứng `NULL`.

## `fn_sales_delete_line`

Input mã đơn, số dòng; output mã/số dòng và `deleted`; xóa `dong_don`
(R7/B06/B11). Chỉ xóa ở đơn nháp chưa trả. Nếu đồ uống còn topping con,
function từ chối; xóa topping trước để không phá FK và quan hệ nghiệp vụ.

## `fn_sales_update_order`

Input mã đơn, kênh, loại/giá trị giảm và customer tùy chọn; output kênh,
giảm thực tế, phải trả; ghi `don_hang` (R6/R8/R10, B08–B11). Khóa đơn trước
khi xét trạng thái. Từ chối sửa đơn đã thanh toán, hoàn tất hoặc hủy; chỉ
đổi kênh khi `NHAP`. Tham số `NULL` giữ trường tương ứng, riêng JSON customer
không NULL được kiểm và ghi các trường của object; chuyển sang `GIAO_HANG`
phải có đủ thông tin sau cập nhật. Phần trăm không vượt 100; `KHONG_GIAM`
đòi giá trị 0. Tổng trả lấy từ function chung.

## `fn_sales_confirm_order`

Input mã đơn, nhân viên; output trạng thái, thời điểm xác nhận và các tổng;
ghi `don_hang`, `dong_don` (R7/R9/R10, B02/B06–B11). Khóa đơn, lấy thời điểm
thực và kiểm SELL. Chỉ xác nhận đơn `NHAP` chưa trả có ít nhất một món chính.
Cập nhật giá chốt của mọi dòng theo giá danh mục tại thời điểm xác nhận rồi
chuyển `DA_XAC_NHAN`; từ đây các operation dòng nháp bị từ chối.

## `fn_sales_pay_order`

Input mã đơn, phương thức, mã tham chiếu; output trạng thái, thời điểm, phải
trả; ghi `don_hang` (R9/R10, B10/B11). `FOR UPDATE` trên hàng đơn tuần tự
hóa hai request thanh toán: request sau đợi, đọc trạng thái đã trả rồi bị
từ chối. Chỉ đơn `DA_XAC_NHAN`/`CHUA_THANH_TOAN` được trả. Chuyển khoản
cần mã tham chiếu có nội dung; tiền mặt không bắt buộc. Timestamp lấy sau
khóa, báo cáo doanh thu dùng **ngày thanh toán** chứ không dùng ngày tạo.

```sql
-- Khóa hàng là điều kiện để phép kiểm trạng thái và ghi thanh toán nguyên tử.
SELECT * INTO d FROM don_hang WHERE ma_don = p_order_id FOR UPDATE;
IF d.trang_thai_don <> 'DA_XAC_NHAN'
   OR d.trang_thai_tt <> 'CHUA_THANH_TOAN' THEN
    RAISE EXCEPTION 'Đơn phải ở DA_XAC_NHAN và chưa thanh toán';
END IF;
```

## `fn_sales_change_status`

Input mã đơn, trạng thái đích, nhân viên; output trạng thái đơn/thanh toán;
ghi `don_hang` (R9/B10/B11). Khóa đơn, kiểm SELL rồi áp dụng state machine:
`DA_XAC_NHAN` đã trả → `DANG_CHE_BIEN` → `HOAN_TAT`; `NHAP` hoặc
`DA_XAC_NHAN` **chưa trả** → `HUY`. Không hủy đơn đã trả vì contract không
có refund. Từ chối trạng thái đích khác ba giá trị đó hoặc chuyển sai bước.
