# HỆ THỐNG QUẢN LÝ CHUỖI CỬA HÀNG THỰC PHẨM VÀ ĐỒ UỐNG

**Đồ án môn Cơ sở dữ liệu — Nhóm 11**  
**Phần mã nguồn SQL**

## 1. Giới thiệu

Thư mục này chứa phần mã nguồn SQL của đồ án, được xây dựng trên hệ quản trị cơ sở dữ liệu **PostgreSQL 17**. Mục tiêu là quản lý thống nhất dữ liệu nhân sự, bán hàng, sản phẩm, nguyên liệu và nhập hàng tại nhiều chi nhánh; đồng thời hỗ trợ theo dõi tồn kho và thống kê doanh thu.

Mã nguồn bao gồm lược đồ cơ sở dữ liệu, các ràng buộc toàn vẹn, hàm xử lý nghiệp vụ, view, trigger, sequence và các truy vấn có tham số.

**Mã nguồn đầy đủ của hệ thống** (cơ sở dữ liệu, backend, giao diện, dữ liệu mẫu, tài liệu và kiểm thử) được lưu trữ tại GitHub:

<https://github.com/theanh-28/food-beverage-chain-management>

## 2. Thành viên và phân công công việc

| Họ và tên | MSSV | Phần việc phụ trách |
|---|---|---|
| Trương Thế Anh | 23001829 | Điều phối nhóm; thống nhất thiết kế cơ sở dữ liệu và các ràng buộc chung; tích hợp, rà soát và kiểm thử SQL toàn hệ thống. |
| Hoàng Hoài Nam | 22001619 | Module Sales: lập đơn hàng, dòng món và topping, giảm giá, xác nhận, thanh toán, chuyển trạng thái và tra cứu đơn hàng (10 thao tác). |
| Lê Nguyễn Trung Kiên | 24002034 | Module Inventory: danh mục sản phẩm, nguyên liệu, nhà cung cấp, công thức, phiếu nhập, tồn kho và cảnh báo (14 thao tác). |
| Lê Ngọc Hiển | 24002001 | Module HR & Analytics: chi nhánh, nhân viên, quyền thao tác, phân công, cây quản lý và thống kê (14 thao tác). |

## 3. Tổng quan cơ sở dữ liệu

Cơ sở dữ liệu gồm **13 bảng nghiệp vụ**, 30 function, 10 view, 1 trigger và 2 sequence được sử dụng trực tiếp trong nghiệp vụ. Hệ thống cung cấp 38 thao tác nghiệp vụ thông qua lớp tích hợp SQL của ứng dụng.

| Nhóm dữ liệu | Các bảng |
|---|---|
| Nhân sự và chi nhánh | `chi_nhanh`, `nhan_vien`, `nhan_vien_quyen`, `phan_cong` |
| Bán hàng | `don_hang`, `dong_don` |
| Sản phẩm và kho | `san_pham`, `nguyen_lieu`, `cong_thuc`, `nha_cung_cap`, `phieu_nhap`, `chi_tiet_nhap`, `ton` |

Các khóa chính, khóa ngoại, UNIQUE, NOT NULL và CHECK bảo vệ tính toàn vẹn ở cấp bảng. Các function và trigger xử lý những quy tắc cần kiểm tra nhiều dòng, nhiều bảng hoặc trạng thái nghiệp vụ.

Tiền và đơn giá được lưu bằng `numeric(14,2)`; định lượng và ngưỡng tồn bằng `numeric(14,3)`. Tổng tiền đơn hàng, thành tiền nhập, tổng giá trị phiếu nhập và lượng tồn được tính từ dữ liệu gốc thay vì lưu thêm cột dư thừa.

## 4. Cấu trúc mã nguồn

```text
database/
├── migrations/
│   ├── 001_create_tables.sql
│   ├── 002_base_constraints.sql
│   ├── 003_review_schema_alignment.sql
│   ├── 004_install_business_objects.sql
│   ├── 005_nonempty_identifiers.sql
│   ├── 006_numeric_domain_validation.sql
│   ├── 007_integrity_and_date_validation.sql
│   └── 008_sales_confirmation_integrity.sql
├── modules/
│   ├── hr_analytics/
│   ├── inventory/
│   └── sales/
├── technical/
│   └── list_tables.sql
└── README.md
```

| Thành phần | Chức năng |
|---|---|
| `migrations/` | Khởi tạo lược đồ, cài đặt đối tượng SQL và bổ sung các ràng buộc theo thứ tự. |
| `modules/*/*_objects.sql` | Định nghĩa SQL ban đầu của từng nhóm nghiệp vụ, được lưu để tra cứu mã nguồn. |
| `modules/*/queries/` | Truy vấn đọc dữ liệu, tìm kiếm và thống kê. |
| `modules/*/procedures/` | Các câu SQL gọi function xử lý nghiệp vụ có tham số. |
| `modules/*/tests/` | Dữ liệu và đối tượng hỗ trợ kiểm thử module (nếu có). |
| `technical/` | Truy vấn siêu dữ liệu hỗ trợ hệ thống, không thuộc nghiệp vụ. |

### Các nhóm nghiệp vụ

| Module | Số thao tác | Chức năng |
|---|---:|---|
| Sales | 10 | Lập đơn, quản lý món và topping, giảm giá, xác nhận, thanh toán, chuyển trạng thái và tra cứu đơn hàng. |
| Inventory | 14 | Quản lý sản phẩm, nguyên liệu, nhà cung cấp, công thức, phiếu nhập, tồn kho và cảnh báo. |
| HR & Analytics | 14 | Quản lý chi nhánh, nhân viên, quyền, phân công, cây quản lý và thống kê. |
| **Tổng** | **38** | |

## 5. Khởi tạo cơ sở dữ liệu

### 5.1. Chạy riêng phần SQL

Yêu cầu PostgreSQL 17, công cụ `psql` và một cơ sở dữ liệu trống. Ví dụ trên PowerShell, tại thư mục chứa `README.md` và `migrations/`:

```powershell
createdb -U postgres fnb_submission

Get-ChildItem .\migrations\*.sql | Sort-Object Name | ForEach-Object {
    psql -U postgres -d fnb_submission -v ON_ERROR_STOP=1 -1 -f $_.FullName
    if ($LASTEXITCODE -ne 0) { throw "Khởi tạo thất bại: $($_.Name)" }
}
```

Thay tên tài khoản PostgreSQL và tên cơ sở dữ liệu nếu cần. Có thể sử dụng pgAdmin thay cho `psql`; thực thi lần lượt các migration từ 001 đến 008, mỗi file trong một transaction và dừng nếu phát sinh lỗi.

| Migration | Nội dung chính |
|---|---|
| 001 | Tạo 13 bảng nghiệp vụ. |
| 002 | Bổ sung các ràng buộc và chỉ mục nền tảng. |
| 003 | Điều chỉnh ràng buộc email và tính duy nhất số phục vụ theo ngày nghiệp vụ. |
| 004 | Cài đặt function, view, trigger và sequence nghiệp vụ. |
| 005 | Kiểm tra mã định danh và mã quyền không rỗng. |
| 006 | Kiểm tra miền giá trị số trước khi ép kiểu. |
| 007 | Bổ sung ràng buộc giảm giá, văn bản bắt buộc và tính hợp lệ về thời gian. |
| 008 | Kiểm tra trạng thái sản phẩm và khóa dữ liệu trước khi xác nhận đơn. |

Các file `*_objects.sql` không được chạy lại sau khi đã cài migration. Định nghĩa function có hiệu lực là định nghĩa được cài sau cùng theo thứ tự migration. Các file trong `queries/` và `procedures/` sử dụng tham số Psycopg dạng `%(ten_tham_so)s`; để chạy trực tiếp trong trình soạn thảo SQL cần thay tham số bằng giá trị phù hợp, hoặc gọi function tương ứng.

### 5.2. Chạy cùng hệ thống đầy đủ

Sử dụng repository GitHub đã nêu ở mục 1 và thực hiện theo hướng dẫn cài đặt tại đó. Hệ thống có trình chạy migration `scripts/migrate.py`, quản lý thứ tự áp dụng và checksum trong bảng kỹ thuật `schema_migrations`, cùng script `scripts/seed_demo.py` để tạo dữ liệu mẫu.

Nếu cần chạy backend hoặc giao diện, nên khởi tạo một cơ sở dữ liệu trống bằng trình chạy migration của dự án thay vì dùng cách chạy SQL thủ công ở mục 5.1. Cách chạy thủ công không tạo lịch sử migration mà ứng dụng cần để kiểm tra trạng thái sẵn sàng.

## 6. Quy tắc và phạm vi nghiệp vụ

- Đơn hàng chỉ được thanh toán một lần; đơn đã thanh toán phải được bảo toàn giá chốt và nội dung tính tiền. Topping thuộc đúng dòng đồ uống trong cùng đơn.
- Nhân viên thực hiện giao dịch phải có quyền và phân công phù hợp tại chi nhánh, theo thời điểm nghiệp vụ ở múi giờ `Asia/Ho_Chi_Minh`.
- Công thức đã có dòng đơn sử dụng không được thay đổi hồi tố; khi cần đổi định lượng, sử dụng mã sản phẩm mới.
- Tồn kho được suy ra từ lượng nhập và tiêu hao của các đơn hoàn tất; hệ thống theo dõi và cảnh báo tồn thấp, không tự động giữ kho hoặc chặn bán theo lượng tồn.
- Doanh thu được tính theo các đơn đã thanh toán; tổng giá trị phiếu nhập được tính bằng phép nhân số lượng với đơn giá và phép tổng hợp trong PostgreSQL.

Phạm vi đồ án không bao gồm hoàn tiền, chia nhỏ thanh toán, quản lý lô và hạn sử dụng, chuyển kho hoặc tính lương. Một số quy tắc liên bảng được bảo vệ qua các function nghiệp vụ; không phải mọi thao tác DML trực tiếp đều được kiểm soát tương đương. Việc đồng bộ đồng thời quyền và phân công giữa các module chưa được bảo đảm toàn diện.

## 7. Kiểm thử và tài liệu

Mã nguồn được kiểm thử trên PostgreSQL 17, bao gồm khởi tạo cơ sở dữ liệu, nâng cấp migration, ràng buộc toàn vẹn, xử lý nghiệp vụ, rollback và một số trường hợp thao tác đồng thời.

Bộ kiểm thử tự động, hướng dẫn chạy ứng dụng, đặc tả cơ sở dữ liệu và quy tắc nghiệp vụ được cung cấp trong repository đầy đủ tại <https://github.com/theanh-28/food-beverage-chain-management>.
