# Phân công SQL - HR & Analytics

**Phụ trách:** Lê Ngọc Hiển. **Nhánh:** `feat/sql-hr-analytics`. Phạm vi: `CHI_NHANH`, `NHAN_VIEN`, `NHAN_VIEN_QUYEN`, `PHAN_CONG`, 10 operation HR và 4 operation Analytics.

Triển khai chi nhánh/nhân viên, người phụ trách, cấp trên, quyền, phân công, cây quản lý; doanh thu, sản phẩm bán chạy và luồng tồn. Bao phủ R1-R4, R15, B01-B05. Dùng Recursive CTE cho cây/cycle, kiểm tra chồng ca và đối tượng thực hiện.

CHI_NHANH và NHAN_VIEN có FK vòng `DEFERRABLE`: khởi tạo người phụ trách trong cùng Transaction. Cung cấp database object quyền/phân công cho Sales/Inventory. Analytics đọc dữ liệu chính thức từ Sales/Inventory. Kiểm thử cycle, phụ trách sai chi nhánh, chồng ca và quyền/phân công không bao phủ. PR từ `feat/sql-hr-analytics` phải có SQL, contract, test và ảnh hưởng liên module.
