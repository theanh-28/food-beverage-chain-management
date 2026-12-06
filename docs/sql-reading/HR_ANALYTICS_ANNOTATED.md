# Đọc SQL HR và Analytics

Nguồn bất biến: [`hr_objects.sql`](../../database/modules/hr_analytics/hr_objects.sql),
được tích hợp qua migration 004 tại baseline `a7e48572036d6b97e739fa56c8981e191b3713df`.
Các đoạn SQL dưới đây là trích dẫn để học cơ chế, không phải object cài đặt thứ hai.
Truy vấn thực thi ở `database/modules/hr_analytics/{procedures,queries}`; `NULL`
ở bộ lọc tùy chọn thường nghĩa là không giới hạn.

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

Đầu vào: nhân viên, mã quyền (`SELL`/`NHAP_HANG`), chi nhánh, `timestamptz`.
Kết quả trả về: `allowed`, `reason_code`; đọc `nhan_vien`, `chi_nhanh`,
`nhan_vien_quyen`, `phan_cong`, không ghi. Quy tắc B02 yêu cầu người đang làm,
chi nhánh hoạt động, có đúng quyền và có ca tại chi nhánh/thời điểm ấy. Mã lý do lần lượt là
`EMPLOYEE_NOT_FOUND`, `EMPLOYEE_INACTIVE`, `BRANCH_NOT_FOUND`,
`BRANCH_INACTIVE`, `PERMISSION_DENIED`, `NO_ACTIVE_ASSIGNMENT`; thành công trả
`reason_code = NULL`.

Đoạn dưới là **toàn bộ phần thân**, lấy từ
[`fn_check_employee_permission`](../../database/modules/hr_analytics/hr_objects.sql)
và chỉ thêm hai dòng chú thích. CTE `local_time` được dùng trong `FROM` của CTE
`decision`, nên `t` có phạm vi hợp lệ:

```sql
-- Đổi thời điểm thực sang ngày và giờ Việt Nam trước khi xét ca.
WITH local_time AS (SELECT occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS t),
decision AS (
    SELECT CASE
        WHEN nv.ma_nv IS NULL THEN 'EMPLOYEE_NOT_FOUND'
        WHEN nv.trang_thai_nv <> 'DANG_LAM' THEN 'EMPLOYEE_INACTIVE'
        WHEN cn.ma_cn IS NULL THEN 'BRANCH_NOT_FOUND'
        WHEN cn.trang_thai_cn <> 'HOAT_DONG' THEN 'BRANCH_INACTIVE'
        WHEN NOT EXISTS (SELECT FROM nhan_vien_quyen
                         WHERE ma_nv = employee_id AND quyen_thao_tac = permission)
            THEN 'PERMISSION_DENIED'
        -- Khoảng [bắt đầu, kết thúc) cho phép hai ca liền nhau không chồng.
        WHEN NOT EXISTS (SELECT FROM phan_cong
                         WHERE ma_nv = employee_id AND ma_cn = branch_id
                           AND ngay_lam = t::date AND gio_bat_dau <= t::time AND t::time < gio_ket_thuc)
            THEN 'NO_ACTIVE_ASSIGNMENT'
    END AS reason
    FROM local_time
    LEFT JOIN nhan_vien nv ON nv.ma_nv = employee_id
    LEFT JOIN chi_nhanh cn ON cn.ma_cn = branch_id
)
SELECT reason IS NULL, reason FROM decision;
```

Đây là phần thân trong phạm vi tham số của function, không phải câu SQL chạy
độc lập. Hàm không tự khóa hàng; thao tác ghi gọi nó trong giao dịch nghiệp vụ.

## `fn_hr_validate_object`

Đầu vào: JSONB, danh sách trường cho phép, trường kiểu numeric/object; kết quả `void`; không
ghi. Từ chối JSON không phải object, trường lạ, sai kiểu, ngày tương đối và giờ
`24:00` ngoài định dạng contract. Dùng trước `jsonb_populate_record` để lỗi
contract được báo rõ thay vì phụ thuộc lỗi ép kiểu của PostgreSQL.

## `fn_hr_save_employee`

Đầu vào: hồ sơ JSONB; kết quả `vw_hr_employee`; ghi `nhan_vien`. R2 quản lý
hồ sơ nhân viên; R3 và B03 bảo vệ quan hệ quản lý không có chu trình.
`jsonb_populate_record(old_row, data)` tạo cập nhật một phần: trường không được truyền vào giữ giá trị
cũ, JSON `null` là yêu cầu xóa nếu cột cho phép. Khóa `nhan_vien, chi_nhanh`
ở `SHARE ROW EXCLUSIVE` để tuần tự hóa thay đổi cây và người phụ trách. Từ chối
chuyển/nghỉ khi còn phụ trách chi nhánh, tự quản lý hay chu trình nhiều cấp.

Đoạn trích từ
[`fn_hr_save_employee`](../../database/modules/hr_analytics/hr_objects.sql),
chỉ thêm chú thích; `e` là hồ sơ sau khi gộp dữ liệu cũ với JSON gửi vào:

```sql
-- UNION khử mã cấp trên đã gặp, nên truy vết kết thúc cả khi dữ liệu cũ có vòng.
WITH RECURSIVE ancestors(id) AS (
    SELECT e.manager_id
    UNION
    SELECT nv.ma_nv_cap_tren
    FROM nhan_vien nv JOIN ancestors a ON nv.ma_nv = a.id
)
SELECT FROM ancestors WHERE id = e.employee_id;
```

## `fn_hr_save_branch`

Đầu vào là JSONB chi nhánh, gồm hồ sơ người phụ trách khi tạo; kết quả trả về
`vw_hr_branch`; ghi `chi_nhanh` và có thể `nhan_vien` (yêu cầu R1). Cùng thứ tự
khóa bảng với `fn_hr_save_employee`. Khi tạo, mã nhân viên phụ trách phải mới,
đang làm và thuộc chính chi nhánh. FK hai chiều `DEFERRABLE INITIALLY DEFERRED`
cho phép tạo nhân viên trước hàng chi nhánh trong cùng giao dịch; lỗi bất kỳ
hoàn tác cả hai hàng. Khi sửa, trường `manager` vắng giữ người cũ; nếu có thì kiểm
đúng mã, chi nhánh và trạng thái.

Đoạn trích từ
[`fn_hr_save_branch`](../../database/modules/hr_analytics/hr_objects.sql),
trong phạm vi nhánh tạo chi nhánh mới; các biến `data`, `b`, `manager` và
`creating` được khai báo trong hàm gốc:

```sql
-- Tạo nhân viên phụ trách trong giao dịch hiện tại trước khi INSERT chi nhánh.
IF creating OR data ? 'manager' THEN
    IF creating THEN
        IF EXISTS (SELECT FROM nhan_vien WHERE ma_nv = data->'manager'->>'employee_id') THEN
            RAISE EXCEPTION 'Nhân viên phụ trách khởi tạo phải có mã mới';
        END IF;
        manager := fn_hr_save_employee(data->'manager');
    ELSE
        PERFORM fn_hr_validate_object(data->'manager', ARRAY['employee_id']);
        SELECT * INTO manager FROM vw_hr_employee
        WHERE employee_id = data->'manager'->>'employee_id';
    END IF;
    -- Dù tạo hay sửa, người phụ trách phải đang làm đúng tại chi nhánh này.
    IF manager.employee_id IS NULL OR manager.branch_id IS DISTINCT FROM b.branch_id
       OR manager.status <> 'DANG_LAM' THEN
        RAISE EXCEPTION 'Người phụ trách phải đang làm tại chi nhánh';
    END IF;
    b.manager_id := manager.employee_id;
END IF;
```

Đây là **đoạn trích minh họa** việc xác định và kiểm tra người phụ trách khi tạo
hoặc cập nhật chi nhánh. Phần ghi dữ liệu vào bảng `chi_nhanh` nằm ở các câu lệnh
tiếp theo trong hàm gốc.

## `fn_hr_save_assignment`

Đầu vào là JSONB ca; kết quả trả về `vw_hr_assignment`; ghi `phan_cong`
(yêu cầu R4, quy tắc B04). Khóa
hàng `nhan_vien FOR UPDATE` trước khi đọc `max(so_pc)+1` để hai yêu cầu của
cùng người không cấp cùng số. Kiểm tra ca chồng trên **mọi chi nhánh** bằng hai
khoảng nửa mở: `old.start < new.end AND new.start < old.end`. Trường không được
truyền vào giữ giá trị cũ khi sửa; thiếu `assignment_no` là ca mới. Từ chối nhân
viên không tồn tại, ca sửa không tồn tại, chồng giờ hoặc dữ liệu ngoài giới hạn.

Đoạn trích từ
[`fn_hr_save_assignment`](../../database/modules/hr_analytics/hr_objects.sql),
trong phạm vi kiểm khóa và chồng ca:

```sql
-- Cùng một nhân viên phải được xử lý lần lượt trước khi cấp so_pc.
PERFORM FROM nhan_vien WHERE ma_nv = data->>'employee_id' FOR UPDATE;
-- Hai ca chồng khi điểm đầu mỗi ca nhỏ hơn điểm cuối ca còn lại.
IF EXISTS (SELECT FROM phan_cong WHERE ma_nv = a.employee_id AND ngay_lam = a.work_date
           AND so_pc <> a.assignment_no AND gio_bat_dau < a.end_time AND a.start_time < gio_ket_thuc)
THEN RAISE EXCEPTION 'Nhân viên có ca chồng giờ'; END IF;
```

## `fn_hr_save_permissions`

Đầu vào: mã nhân viên và mảng JSON quyền; kết quả là mã và số quyền; ghi
`nhan_vien_quyen` (R2, B02). Khóa nhân viên, kiểm tra từng đối tượng JSON rồi xóa
tập cũ và chèn `DISTINCT` tập mới trong cùng giao dịch. Mảng rỗng thu hồi
toàn bộ quyền. Từ chối mã quyền trống, có khoảng trắng ở hai đầu hoặc quá
40 ký tự. Đây là **thay toàn bộ tập**, không phải bổ sung từng quyền.

## `vw_hr_paid_orders`

View đọc `don_hang` đã `DA_THANH_TOAN`; ngày báo cáo là **ngày thanh toán** tại
Việt Nam, không phải ngày tạo. Là nguồn lọc chung cho hai báo cáo sau.

## `fn_hr_top_products`

Đầu vào: chi nhánh/ngày đầu/ngày cuối tùy chọn; kết quả gồm mã, tên, tổng lượng,
tiền hàng trước giảm giá và `dense_rank`; đọc view đơn đã trả, `dong_don`,
`san_pham` (R15). Điều kiện `p_* IS NULL OR ...` bỏ bộ lọc tương ứng. Tiền
hàng dùng `don_gia_chot` từng dòng, không lấy giá danh mục hiện tại. Xếp hạng
theo số lượng; các sản phẩm đồng hạng có cùng `dense_rank`.

## `fn_hr_revenue`

Đầu vào: chi nhánh, kỳ, `group_by` (`day`, `branch`, `sales_channel`); kết quả gồm
period/branch/channel/revenue; chỉ đọc (R15). Từ chối `group_by` khác ba giá
trị đã duyệt. Gọi `fn_calculate_order_totals` của Sales để tính **số phải trả
sau giảm giá**, rồi nhóm theo chiều được chọn.

Đoạn sau chỉ là **mệnh đề FROM/WHERE** của
[`fn_hr_revenue`](../../database/modules/hr_analytics/hr_objects.sql),
không phải câu lệnh SQL độc lập:

```sql
-- LATERAL tính mỗi đơn bằng đúng công thức Sales; không tự tính lại giảm giá.
FROM vw_hr_paid_orders o
CROSS JOIN LATERAL fn_calculate_order_totals(o.order_id) t
WHERE (p_branch IS NULL OR o.branch_id = p_branch)
  AND o.paid_on BETWEEN p_from AND p_to
```

## Recursive CTE của operation `hr.management_tree`

Không nằm trong file object vì đây là truy vấn thực thi. Xem
[`management_tree.sql`](../../database/modules/hr_analytics/queries/management_tree.sql).
Điểm bắt đầu là một nhân viên hoặc tất cả gốc khi đầu vào `NULL`; bước đệ quy
nối nhân viên con qua `ma_nv_cap_tren`. Khác với `fn_hr_save_employee` dùng
`UNION` để phát hiện chu trình khi đi ngược lên cấp trên, truy vấn này dùng
`UNION ALL` kết hợp mảng `path` (chỉ duyệt khi mã chưa nằm trong `path`) và
`depth` để duyệt toàn bộ cây quản lý theo thứ tự từ trên xuống. Function lưu
nhân viên ngăn chu trình, nên việc duyệt cây trên dữ liệu hợp lệ luôn kết thúc.

Đoạn trích từ truy vấn
[`hr.management_tree`](../../database/modules/hr_analytics/queries/management_tree.sql):

```sql
-- Chọn gốc được yêu cầu, hoặc mọi gốc nếu không truyền mã nhân viên.
SELECT employee_id, manager_id, 0, ARRAY[employee_id::text]
FROM vw_hr_employee
WHERE employee_id = %(employee_id)s OR (%(employee_id)s::text IS NULL AND manager_id IS NULL)
```

Đây là nhánh neo của Recursive CTE; nhánh đệ quy nối cấp dưới và tạo `path`
trong file truy vấn gốc.
