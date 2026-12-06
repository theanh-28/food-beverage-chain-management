"""Dữ liệu trình diễn, chạy thủ công sau migration 001–004 trên database riêng."""

from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import os

import psycopg
from psycopg.types.json import Jsonb


ROOT = Path(__file__).resolve().parents[1]
VN = ZoneInfo("Asia/Ho_Chi_Minh")
TABLES = (
    "chi_nhanh", "nhan_vien", "nhan_vien_quyen", "phan_cong", "nha_cung_cap",
    "nguyen_lieu", "san_pham", "cong_thuc", "phieu_nhap", "chi_tiet_nhap",
    "ton", "don_hang", "dong_don",
)
BRANCHES = ("CN_DEMO_1", "CN_DEMO_2", "CN_DEMO_3")
EXPECTED = dict(zip(TABLES, (3, 15, 30, 75, 4, 15, 20, 40, 6, 45, 3, 60, 79)))
INGREDIENTS = (
    "Trà đen", "Trà xanh", "Cà phê", "Sữa tươi", "Sữa đặc", "Đường", "Trân châu",
    "Thạch dừa", "Bột cacao", "Bột matcha", "Chanh", "Dâu", "Đào", "Bột mì", "Phô mai",
)
PRODUCTS = (
    ("Trà sữa truyền thống", "DO_UONG", 35000), ("Trà sữa matcha", "DO_UONG", 42000),
    ("Trà đào", "DO_UONG", 39000), ("Trà chanh", "DO_UONG", 28000),
    ("Cà phê sữa", "DO_UONG", 32000), ("Cà phê đen", "DO_UONG", 27000),
    ("Bạc xỉu", "DO_UONG", 36000), ("Ca cao nóng", "DO_UONG", 37000),
    ("Sữa dâu", "DO_UONG", 40000), ("Trà xanh sữa", "DO_UONG", 38000),
    ("Bánh mì phô mai", "DO_AN_VAT", 45000), ("Bánh quy bơ", "DO_AN_VAT", 25000),
    ("Bánh cacao", "DO_AN_VAT", 48000), ("Bánh dâu", "DO_AN_VAT", 52000),
    ("Bánh mì nướng", "DO_AN_VAT", 30000), ("Khoai chiên", "DO_AN_VAT", 35000),
    ("Trân châu đen", "TOPPING", 8000), ("Thạch dừa", "TOPPING", 7000),
    ("Kem phô mai", "TOPPING", 10000), ("Trân châu trắng", "TOPPING", 9000),
)


def op(cursor, path, **params):
    """Gọi đúng SQL operation của sản phẩm để seed không đi đường tắt nghiệp vụ."""

    cursor.execute((ROOT / path).read_text(encoding="utf-8"), {
        key: Jsonb(value) if isinstance(value, (dict, list)) else value
        for key, value in params.items()
    })
    return cursor.fetchall()


def main():
    """Tạo bộ demo idempotent, từ chối trộn với dữ liệu không thuộc bộ mẫu."""

    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("Cần DATABASE_URL trỏ tới database thử nghiệm hoặc database đã được phép seed.")
    # Ca hiện tại được tính một lần khi tạo dữ liệu mẫu; chạy lại không chuyển ca
    # sang ngày mới. Buổi trình diễn ngày khác cần phân công lại hoặc dựng database mẫu mới.
    seed_now = datetime.now(VN)
    today = seed_now.date()
    with psycopg.connect(url) as conn:
        with conn.cursor() as cur:
            # Hai lần tạo dữ liệu mẫu đồng thời phải đi lần lượt trước khi đếm dữ liệu.
            cur.execute("SELECT pg_advisory_xact_lock(824671, 4)")
            cur.execute("SELECT name FROM schema_migrations WHERE name = '004_install_business_objects.sql'")
            if cur.fetchone() is None:
                raise RuntimeError("Cần áp dụng migration 001–004 trước khi seed.")
            counts = {}
            for table in TABLES:
                cur.execute(f"SELECT count(*) FROM {table}")
                counts[table] = cur.fetchone()[0]
            if any(counts.values()):
                # Chỉ nhận đúng bộ dữ liệu mẫu cũ; không ghi đè dữ liệu người dùng.
                cur.execute("SELECT ma_cn FROM chi_nhanh ORDER BY ma_cn")
                existing = tuple(row[0] for row in cur.fetchall())
                cur.execute("SELECT ma_don FROM don_hang ORDER BY ma_don")
                orders = [row[0] for row in cur.fetchall()]
                cur.execute("SELECT ma_nv FROM nhan_vien ORDER BY ma_nv")
                employees = [row[0] for row in cur.fetchall()]
                cur.execute("SELECT ma_sp FROM san_pham ORDER BY ma_sp")
                products = [row[0] for row in cur.fetchall()]
                cur.execute("SELECT ma_nl FROM nguyen_lieu ORDER BY ma_nl")
                ingredients = [row[0] for row in cur.fetchall()]
                cur.execute("SELECT ma_ncc FROM nha_cung_cap ORDER BY ma_ncc")
                suppliers = [row[0] for row in cur.fetchall()]
                cur.execute("SELECT so_phieu FROM phieu_nhap ORDER BY so_phieu")
                receipts = [row[0] for row in cur.fetchall()]
                if (existing == BRANCHES and counts == EXPECTED
                        and orders == [f"DEMO{i:04d}" for i in range(1, 61)]
                        and employees == [f"NV_DEMO_{i:02d}" for i in range(1, 16)]
                        and products == [f"SP_DEMO_{i:02d}" for i in range(1, 21)]
                        and ingredients == [f"NL_DEMO_{i:02d}" for i in range(1, 16)]
                        and suppliers == [f"NCC_DEMO_{i}" for i in range(1, 5)]
                        and receipts == [f"PN{i}" for i in range(1, 7)]):
                    print("Dữ liệu mẫu đã có; không tạo trùng.")
                    return
                raise RuntimeError("Database đã có dữ liệu ngoài hoặc khác bộ seed; dừng an toàn, không ghi thêm.")

            for branch_no, branch_id in enumerate(BRANCHES, 1):
                # Function HR tạo chi nhánh và người phụ trách trong một giao dịch;
                # các ca lịch sử cho phép phiếu/đơn mẫu đi qua kiểm quyền SQL.
                manager = f"NV_DEMO_{(branch_no - 1) * 5 + 1:02d}"
                staff = {
                    "employee_id": manager, "name": f"Quản lý chi nhánh {branch_no}",
                    "phone": f"090880{branch_no:04d}", "email": f"quanly{branch_no}@demo.example",
                    "start_date": str(today - timedelta(days=180)), "status": "DANG_LAM",
                    "role": "Quản lý", "salary": 12000000, "branch_id": branch_id, "manager_id": None,
                }
                op(cur, "database/modules/hr_analytics/procedures/save_branch.sql", branch={
                    "branch_id": branch_id, "name": f"Chi nhánh {branch_no} — Thành phố Hồ Chí Minh",
                    "address": f"{branch_no * 25} Nguyễn Văn Trỗi, TP. Hồ Chí Minh",
                    "phone": f"0283800{branch_no:04d}", "opened_on": str(today - timedelta(days=200)),
                    "status": "HOAT_DONG", "manager": staff,
                })
                for offset in range(2, 6):
                    number = (branch_no - 1) * 5 + offset
                    op(cur, "database/modules/hr_analytics/procedures/save_employee.sql", employee={
                        "employee_id": f"NV_DEMO_{number:02d}",
                        "name": ("Nhân viên bán hàng", "Nhân viên kho", "Nhân viên phục vụ", "Nhân viên pha chế")[offset - 2] + f" {branch_no}",
                        "phone": f"090881{number:04d}", "email": f"nhanvien{number}@demo.example",
                        "start_date": str(today - timedelta(days=90)), "status": "DANG_LAM",
                        "role": ("Bán hàng", "Kho", "Phục vụ", "Pha chế")[offset - 2],
                        "salary": 7000000 + offset * 200000, "branch_id": branch_id,
                        "manager_id": manager,
                    })
                for offset in range(1, 6):
                    number = (branch_no - 1) * 5 + offset
                    employee_id = f"NV_DEMO_{number:02d}"
                    op(cur, "database/modules/hr_analytics/procedures/save_permissions.sql", employee_id=employee_id,
                       permissions=[{"permission": permission} for permission in ("SELL", "NHAP_HANG")])
                    op(cur, "database/modules/hr_analytics/procedures/save_assignment.sql", assignment={
                        "employee_id": employee_id, "branch_id": branch_id,
                        "work_date": str(today), "start_time": "00:00", "end_time": "23:59:59",
                        "task": "Ca vận hành và nghiệm thu",
                    })
                for days_ago in range(1, 21):
                    op(cur, "database/modules/hr_analytics/procedures/save_assignment.sql", assignment={
                        "employee_id": manager, "branch_id": branch_id,
                        "work_date": str(today - timedelta(days=days_ago)),
                        "start_time": "00:00", "end_time": "23:59:59",
                        "task": "Ca bán hàng lịch sử mẫu",
                    })

            for index, name in enumerate(INGREDIENTS, 1):
                op(cur, "database/modules/inventory/procedures/save_ingredient.sql", ingredient={
                    "ingredient_id": f"NL_DEMO_{index:02d}", "name": name,
                    "unit": "g" if index not in (4, 11) else "ml",
                    "storage": "Bảo quản nơi khô ráo" if index not in (4, 11, 12, 13) else "Bảo quản lạnh",
                    "status": "DANG_DUNG",
                })
            for index, (name, kind, price) in enumerate(PRODUCTS, 1):
                product_id = f"SP_DEMO_{index:02d}"
                op(cur, "database/modules/inventory/procedures/save_product.sql", product={
                    "product_id": product_id, "name": name, "size": "M" if kind == "DO_UONG" else "Tiêu chuẩn",
                    "type": kind, "description": "Sản phẩm mẫu", "status": "DANG_BAN", "price": price,
                })
                first = (index - 1) % len(INGREDIENTS) + 1
                second = index % len(INGREDIENTS) + 1
                op(cur, "database/modules/inventory/procedures/save_recipe.sql", product_id=product_id,
                   lines=[{"ingredient_id": f"NL_DEMO_{first:02d}", "quantity": 1.250},
                          {"ingredient_id": f"NL_DEMO_{second:02d}", "quantity": 0.500}])
            for index, name in enumerate(("Nông sản Sài Gòn", "Sữa Việt", "Nguyên liệu An Phú", "Thực phẩm Minh Tâm"), 1):
                op(cur, "database/modules/inventory/procedures/save_supplier.sql", supplier={
                    "supplier_id": f"NCC_DEMO_{index}", "name": name,
                    "phone": f"0283900{index:04d}", "email": f"ncc{index}@demo.example",
                    "address": "Thành phố Hồ Chí Minh", "status": "HOP_TAC",
                })
            for branch_no, branch_id in enumerate(BRANCHES, 1):
                employee_id = f"NV_DEMO_{(branch_no - 1) * 5 + 1:02d}"
                for receipt_no in range(2):
                    op(cur, "database/modules/inventory/procedures/create_receipt.sql", receipt={
                        "supplier_id": f"NCC_DEMO_{receipt_no + 1}", "branch_id": branch_id,
                        "employee_id": employee_id, "received_at": seed_now.isoformat(),
                        "note": "Nhập hàng mẫu đầu ngày",
                    }, lines=[{"ingredient_id": f"NL_DEMO_{index:02d}", "quantity": 80.000,
                               "unit_price": 12000} for index in range(1 + receipt_no * 8, 9 + receipt_no * 7)])
                op(cur, "database/modules/inventory/procedures/update_threshold.sql", branch_id=branch_id,
                   ingredient_id="NL_DEMO_15", minimum_threshold="100.000")

            # Đơn lịch sử cần thời điểm riêng; dùng khóa và enum foundation, công thức đã cài trước trigger.
            for number in range(1, 61):
                branch_no = (number - 1) % 3 + 1
                branch_id = BRANCHES[branch_no - 1]
                employee_id = f"NV_DEMO_{(branch_no - 1) * 5 + 1:02d}"
                created = seed_now.replace(hour=12, minute=0, second=0, microsecond=0) - timedelta(days=(number - 1) // 3 + 1)
                status = ("HOAN_TAT", "HOAN_TAT", "DANG_CHE_BIEN", "DA_XAC_NHAN", "NHAP", "HUY")[number % 6]
                paid = status in ("HOAN_TAT", "DANG_CHE_BIEN")
                payment_method = ("TIEN_MAT", "CHUYEN_KHOAN")[number % 2] if paid else None
                cur.execute("""INSERT INTO don_hang
                    (ma_don,thoi_diem_tao,so_phuc_vu,kenh_ban,trang_thai_don,ten_khach,sdt_khach,
                     dia_chi_nhan,loai_giam,gia_tri_giam,phuong_thuc_tt,thoi_diem_tt,trang_thai_tt,ma_tham_chieu,ma_cn,ma_nv_lap)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'KHONG_GIAM',0,%s,%s,%s,%s,%s,%s)""",
                    (f"DEMO{number:04d}", created, number, ("TAI_CHO", "MANG_DI", "GIAO_HANG")[number % 3],
                     status, f"Khách mẫu {number}", f"0910{number:06d}",
                     "Địa chỉ giao hàng mẫu, TP. Hồ Chí Minh" if number % 3 == 2 else None, payment_method,
                     created + timedelta(minutes=20) if paid else None,
                     "DA_THANH_TOAN" if paid else "CHUA_THANH_TOAN",
                     f"CK_DEMO_{number}" if payment_method == "CHUYEN_KHOAN" else None,
                     branch_id, employee_id))
                product = number % 16 + 1
                cur.execute("INSERT INTO dong_don (ma_don,so_dong,ma_sp,so_luong,don_gia_chot) VALUES (%s,1,%s,1,%s)",
                            (f"DEMO{number:04d}", f"SP_DEMO_{product:02d}", PRODUCTS[product - 1][2]))
                if number % 2 == 0 and product <= 10:
                    cur.execute("INSERT INTO dong_don (ma_don,so_dong,ma_sp,so_luong,don_gia_chot,so_dong_cha) VALUES (%s,2,'SP_DEMO_17',1,8000,1)", (f"DEMO{number:04d}",))
            cur.execute("""SELECT count(*) FROM don_hang o
                CROSS JOIN LATERAL fn_check_employee_permission(o.ma_nv_lap, 'SELL', o.ma_cn, o.thoi_diem_tao) p
                WHERE NOT p.allowed""")
            if cur.fetchone()[0]:
                raise RuntimeError("Seed có đơn hàng lịch sử thiếu quyền hoặc ca đúng thời điểm/chi nhánh.")
            cur.execute("""SELECT count(*) FROM dong_don d
                WHERE NOT EXISTS (SELECT FROM cong_thuc c WHERE c.ma_sp = d.ma_sp)""")
            if cur.fetchone()[0]:
                raise RuntimeError("Seed có dòng đơn thiếu công thức.")
            cur.execute("""SELECT count(*) FROM don_hang
                WHERE (trang_thai_don IN ('HOAN_TAT', 'DANG_CHE_BIEN'))
                  IS DISTINCT FROM (trang_thai_tt = 'DA_THANH_TOAN')""")
            if cur.fetchone()[0]:
                raise RuntimeError("Seed có trạng thái đơn và thanh toán không nhất quán.")
            print("Seed hoàn tất: 3 chi nhánh, 15 nhân viên, 20 sản phẩm, 15 nguyên liệu, 4 nhà cung cấp, 6 phiếu nhập, 60 đơn hàng.")


if __name__ == "__main__":
    main()
