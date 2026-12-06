# Đọc SQL HR và Analytics

Nguồn bất biến: [`hr_objects.sql`](../../database/modules/hr_analytics/hr_objects.sql),
được tích hợp qua migration 004 tại baseline `a7e48572036d6b97e739fa56c8981e191b3713df`.
Các đoạn SQL dưới đây là trích dẫn để học cơ chế, không phải object cài đặt thứ hai.
Operation runtime ở `database/modules/hr_analytics/{procedures,queries}`; `NULL`
ở filter tùy chọn thường nghĩa là không giới hạn.

## `vw_hr_employee`

View đọc `nhan_vien`, đổi tên cột hồ sơ sang contract Registry (`employee_id`,
`name`, `branch_id`, `manager_id`...). Không ghi dữ liệu; `fn_hr_save_employee`
trả cùng kiểu hàng để API đọc kết quả nhất quán.

## `vw_hr_branch`

View đọc `chi_nhanh`, đổi tên mã, địa chỉ, trạng thái và người phụ trách sang
contract. `fn_hr_save_branch` trả hàng theo view này.

## `vw_hr_assignment`

View đọc `phan_cong`, trả `(employee_id, assignment_no)` cùng ngày, giờ, nhiệm
vụ, chi nhánh. Khóa ghép của bảng vẫn là nguồn định danh thực tế.

## `fn_check_employee_permission`

Input: nhân viên, mã quyền (`SELL`/`NHAP_HANG`), chi nhánh, `timestamptz`.
Output: `allowed`, `reason_code`; đọc `nhan_vien`, `chi_nhanh`, `nhan_vien_quyen`,
`phan_cong`, không ghi. B02 yêu cầu người đang làm, chi nhánh hoạt động, có đúng
quyền và có ca tại chi nhánh/thời điểm ấy. Reason code lần lượt là
`EMPLOYEE_NOT_FOUND`, `EMPLOYEE_INACTIVE`, `BRANCH_NOT_FOUND`,
`BRANCH_INACTIVE`, `PERMISSION_DENIED`, `NO_ACTIVE_ASSIGNMENT`; thành công trả
`reason_code = NULL`.

```sql
-- Đổi instant sang giờ Việt Nam trước khi đối chiếu ngày và giờ của ca.
WITH local_time AS (
    SELECT occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS t
)
-- Khoảng [bắt đầu, kết thúc): đúng giờ kết thúc không còn thuộc ca.
SELECT 1 FROM phan_cong
WHERE ma_nv = employee_id AND ma_cn = branch_id
  AND ngay_lam = t::date
  AND gio_bat_dau <= t::time AND t::time < gio_ket_thuc;
```

Đoạn trên minh họa hai nhánh của function; đọc source để thấy toàn bộ thứ tự
reason code. Hàm này không tự khóa hàng: function ghi gọi nó trong transaction
nghiệp vụ tương ứng.

## `fn_hr_validate_object`

Input: JSONB, danh sách key cho phép, key numeric/object; output `void`; không
ghi. Từ chối JSON không phải object, key lạ, sai kiểu, ngày tương đối và giờ
`24:00` ngoài định dạng contract. Dùng trước `jsonb_populate_record` để lỗi
contract được báo rõ thay vì phụ thuộc lỗi ép kiểu của PostgreSQL.

## `fn_hr_save_employee`

Input: hồ sơ JSONB; output `vw_hr_employee`; ghi `nhan_vien` (R2/R3, B03).
`jsonb_populate_record(old_row, data)` tạo partial update: key vắng giữ giá trị
cũ, JSON `null` là yêu cầu xóa nếu cột cho phép. Khóa `nhan_vien, chi_nhanh`
ở `SHARE ROW EXCLUSIVE` để tuần tự hóa thay đổi cây và người phụ trách. Từ chối
chuyển/nghỉ khi còn phụ trách chi nhánh, tự quản lý hay chu trình nhiều cấp.

```sql
-- UNION khử mã cấp trên đã gặp, nên traversal kết thúc kể cả dữ liệu cũ có vòng.
WITH RECURSIVE ancestors(id) AS (
    SELECT e.manager_id
    UNION
    SELECT nv.ma_nv_cap_tren
    FROM nhan_vien nv JOIN ancestors a ON nv.ma_nv = a.id
)
SELECT FROM ancestors WHERE id = e.employee_id;
```

## `fn_hr_save_branch`

Input: JSONB chi nhánh, gồm object người phụ trách khi tạo; output
`vw_hr_branch`; ghi `chi_nhanh` và có thể `nhan_vien` (R1, B02). Cùng thứ tự
khóa bảng với `fn_hr_save_employee`. Khi tạo, mã nhân viên phụ trách phải mới,
đang làm và thuộc chính chi nhánh. FK hai chiều `DEFERRABLE INITIALLY DEFERRED`
cho phép tạo nhân viên trước hàng chi nhánh trong cùng transaction; lỗi bất kỳ
rollback cả hai hàng. Khi sửa, key `manager` vắng giữ người cũ; nếu có thì kiểm
đúng mã, chi nhánh và trạng thái.

## `fn_hr_save_assignment`

Input: JSONB ca; output `vw_hr_assignment`; ghi `phan_cong` (R4, B04). Khóa
hàng `nhan_vien FOR UPDATE` trước khi đọc `max(so_pc)+1` để hai request của
cùng người không cấp cùng số. Kiểm ca chồng trên **mọi chi nhánh** bằng hai
khoảng nửa mở: `old.start < new.end AND new.start < old.end`. Key vắng giữ
giá trị cũ khi sửa; thiếu `assignment_no` là ca mới. Từ chối nhân viên không
tồn tại, ca sửa không tồn tại, chồng giờ hoặc dữ liệu ngoài giới hạn.

## `fn_hr_save_permissions`

Input: mã nhân viên và mảng JSON quyền; output mã và số quyền; ghi
`nhan_vien_quyen` (R2, B02). Khóa nhân viên, validate từng object rồi xóa
tập cũ và chèn `DISTINCT` tập mới trong cùng transaction. Mảng rỗng thu hồi
toàn bộ quyền. Từ chối mã quyền trống, có khoảng trắng ở hai đầu hoặc quá
40 ký tự. Đây là **thay toàn bộ tập**, không phải bổ sung từng quyền.

## `vw_hr_paid_orders`

View đọc `don_hang` đã `DA_THANH_TOAN`; ngày báo cáo là **ngày thanh toán** tại
Việt Nam, không phải ngày tạo. Là nguồn lọc chung cho hai báo cáo sau.

## `fn_hr_top_products`

Input: chi nhánh/ngày đầu/ngày cuối tùy chọn; output mã, tên, tổng lượng,
tiền hàng trước giảm giá và `dense_rank`; đọc view đơn đã trả, `dong_don`,
`san_pham` (R15). Điều kiện `p_* IS NULL OR ...` bỏ filter tương ứng. Tiền
hàng dùng `don_gia_chot` từng dòng, không lấy giá danh mục hiện tại. Xếp hạng
theo số lượng; các sản phẩm đồng hạng có cùng `dense_rank`.

## `fn_hr_revenue`

Input: chi nhánh, kỳ, `group_by` (`day`, `branch`, `sales_channel`); output
period/branch/channel/revenue; chỉ đọc (R15). Từ chối `group_by` khác ba giá
trị đã duyệt. Gọi `fn_calculate_order_totals` của Sales để tính **số phải trả
sau giảm giá**, rồi nhóm theo chiều được chọn.

```sql
-- LATERAL tính mỗi đơn bằng đúng công thức Sales; không tự tái diễn giải giảm giá.
FROM vw_hr_paid_orders o
CROSS JOIN LATERAL fn_calculate_order_totals(o.order_id) t
WHERE (p_branch IS NULL OR o.branch_id = p_branch)
  AND o.paid_on BETWEEN p_from AND p_to
```

## Recursive CTE của operation `hr.management_tree`

Không nằm trong file object vì đây là query runtime. Xem
[`management_tree.sql`](../../database/modules/hr_analytics/queries/management_tree.sql).
Điểm bắt đầu là một nhân viên hoặc tất cả gốc khi input `NULL`; bước đệ quy
nối nhân viên con qua `ma_nv_cap_tren`. `path` biểu diễn thứ tự cây, `depth`
biểu diễn cấp quản lý. Function lưu nhân viên ngăn chu trình, nên traversal
trên dữ liệu hợp lệ kết thúc.
