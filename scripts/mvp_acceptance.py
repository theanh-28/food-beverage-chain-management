"""Thu bằng chứng MVP trong schema PostgreSQL CI cách ly, không dùng database demo."""

from decimal import Decimal
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
import os
import subprocess
import sys

import psycopg
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo


ROOT = Path(__file__).resolve().parents[1]
TABLES = {
    "chi_nhanh": 3, "nhan_vien": 15, "san_pham": 20, "nguyen_lieu": 15,
    "nha_cung_cap": 4, "phieu_nhap": 6, "don_hang": 60,
}


def operation(client, name, params=None):
    """Gọi API thật để đối chiếu với truy vấn độc lập trên bảng nghiệp vụ."""

    response = client.post(f"/api/operations/{name}", json={"params": params or {}})
    assert response.status_code == 200, (name, response.text)
    return response.json()["rows"]


def scalar(connection, query, params=()):
    """Lấy một đại lượng từ SQL đối chứng, không gọi function đang kiểm thử."""

    return connection.execute(query, params).fetchone()[0]


def explain(connection, label, query, params=()):
    """Ghi plan và BUFFERS sau ANALYZE; số đo chỉ đại diện dữ liệu seed nhỏ."""

    plan = [row[0] for row in connection.execute("EXPLAIN (ANALYZE, BUFFERS) " + query, params)]
    print(f"EXPLAIN {label}: " + " | ".join(plan))


def main():
    """Cài mới, seed hai lần, đối chiếu API/SQL và dọn schema thử nghiệm."""

    base_url = os.environ["DATABASE_URL"]
    # Mỗi lần chạy dùng schema riêng để bài thử ghi dữ liệu không ảnh hưởng bộ thử
    # hoặc database mẫu đang phục vụ người dùng.
    schema = "mvp_acceptance_" + uuid4().hex
    with psycopg.connect(base_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            url = make_conninfo(base_url, options=f"-csearch_path={schema}")
            environment = {**os.environ, "DATABASE_URL": url}
            def run(script):
                subprocess.run([sys.executable, str(ROOT / "scripts" / script)], env=environment, check=True)

            run("migrate.py")
            with psycopg.connect(url) as connection:
                before = {
                    row[0]: (row[1], row[2]) for row in connection.execute("SELECT name, checksum, applied_at FROM schema_migrations")
                }
                assert len(before) == 8
                for name, (digest, _) in before.items():
                    assert digest == sha256((ROOT / "database/migrations" / name).read_bytes()).hexdigest()
            run("migrate.py")
            with psycopg.connect(url) as connection:
                after = {row[0]: (row[1], row[2]) for row in connection.execute("SELECT name, checksum, applied_at FROM schema_migrations")}
                assert after == before
            print("MIGRATION 001-008: PASS; rerun unchanged")

            run("seed_demo.py")
            with psycopg.connect(url) as connection:
                counts = {table: scalar(connection, sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))) for table in TABLES}
                assert counts == TABLES, counts
            run("seed_demo.py")
            with psycopg.connect(url) as connection:
                assert counts == {table: scalar(connection, sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))) for table in TABLES}
            print(f"SEED twice: PASS {counts}")

            os.environ["DATABASE_URL"] = url
            from app.api import operations as api_operations, system as api_system
            from app.config import settings
            from app.db import connection as app_connection
            from app.main import app
            from dataclasses import replace

            configured = replace(settings, database_url=url, app_mode="database")
            app_connection.settings = configured
            api_operations.settings = configured
            api_system.settings = configured
            client = TestClient(app)
            ready = client.get("/ready")
            assert ready.status_code == 200, ready.text
            business = [item for item in client.get("/api/system/status").json()["operations"] if item["module"] != "system"]
            assert len(business) == 38 and all(item["status"] == "IMPLEMENTED" for item in business)
            print(f"READY/REGISTRY: PASS {ready.json()}, {len(business)} business operations")

            with psycopg.connect(url) as connection:
                paid = scalar(connection, "SELECT count(*) FROM don_hang WHERE trang_thai_tt='DA_THANH_TOAN'")
                revenue = scalar(connection, """
                    WITH line_total AS (
                        SELECT ma_don, sum(so_luong * don_gia_chot) AS amount FROM dong_don GROUP BY ma_don
                    ), billed AS (
                        SELECT CASE WHEN d.loai_giam='PHAN_TRAM' THEN
                            l.amount - round(l.amount * d.gia_tri_giam / 100, 2)
                            WHEN d.loai_giam='SO_TIEN' THEN l.amount - d.gia_tri_giam
                            ELSE l.amount END AS amount
                        FROM don_hang d JOIN line_total l USING (ma_don)
                        WHERE d.trang_thai_tt='DA_THANH_TOAN'
                    ) SELECT coalesce(sum(amount),0) FROM billed
                """)
                dashboard = operation(client, "analytics.dashboard")[0]
                assert int(dashboard["order_count"]) == paid
                assert Decimal(dashboard["revenue"]) == revenue
                print(f"PAID/REVENUE: PASS paid={paid} independent_revenue={revenue}")

                billed = connection.execute("""
                    WITH amounts AS (SELECT ma_don, sum(so_luong*don_gia_chot) amount FROM dong_don GROUP BY ma_don)
                    SELECT (d.thoi_diem_tt AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,
                           d.ma_cn, d.kenh_ban,
                           CASE WHEN d.loai_giam='PHAN_TRAM' THEN a.amount-round(a.amount*d.gia_tri_giam/100,2)
                                WHEN d.loai_giam='SO_TIEN' THEN a.amount-d.gia_tri_giam ELSE a.amount END
                    FROM don_hang d JOIN amounts a USING(ma_don)
                    WHERE d.trang_thai_tt='DA_THANH_TOAN'
                """).fetchall()
                first_day, last_day = min(r[0] for r in billed), max(r[0] for r in billed)
                for grouping, column in (("day", 0), ("branch", 1), ("sales_channel", 2)):
                    expected = {}
                    for row in billed:
                        expected[row[column]] = expected.get(row[column], Decimal(0)) + row[3]
                    actual = operation(client, "analytics.revenue", {"date_from": first_day.isoformat(), "date_to": last_day.isoformat(), "group_by": grouping})
                    key = {"day": "period", "branch": "branch_id", "sales_channel": "sales_channel"}[grouping]
                    assert {r[key]: Decimal(r["revenue"]) for r in actual} == {
                        k.isoformat() if hasattr(k, "isoformat") else k: v for k, v in expected.items()
                    }, grouping
                    print(f"REVENUE {grouping}: PASS groups={len(expected)}")

                top_expected = connection.execute("""
                    SELECT l.ma_sp, sum(l.so_luong), sum(l.so_luong*l.don_gia_chot)
                    FROM don_hang d JOIN dong_don l USING(ma_don)
                    WHERE d.trang_thai_tt='DA_THANH_TOAN' GROUP BY l.ma_sp
                """).fetchall()
                top_actual = operation(client, "analytics.top_products")
                assert {(r["product_id"], int(r["quantity_sold"]), Decimal(r["merchandise_amount"])) for r in top_actual} == set(top_expected)
                print(f"TOP PRODUCTS: PASS products={len(top_expected)}")

                # Đối chứng trực tiếp bảng gốc: không gọi fn_calculate_inventory
                # hoặc view đang được nghiệm thu. Mỗi cặp giữ nguyên đơn vị.
                independent = connection.execute("""
                    WITH received AS (
                        SELECT p.ma_cn, l.ma_nl, sum(l.so_luong_nhap) AS qty
                        FROM phieu_nhap p JOIN chi_tiet_nhap l USING (so_phieu)
                        GROUP BY p.ma_cn, l.ma_nl
                    ), consumed AS (
                        SELECT d.ma_cn, c.ma_nl, sum(l.so_luong * c.dinh_luong) AS qty
                        FROM don_hang d JOIN dong_don l USING (ma_don)
                        JOIN cong_thuc c ON c.ma_sp=l.ma_sp
                        WHERE d.trang_thai_don='HOAN_TAT'
                        GROUP BY d.ma_cn, c.ma_nl
                    )
                    SELECT b.ma_cn, i.ma_nl, i.don_vi_tinh, coalesce(r.qty,0), coalesce(c.qty,0),
                           coalesce(r.qty,0)-coalesce(c.qty,0)
                    FROM chi_nhanh b CROSS JOIN nguyen_lieu i
                    LEFT JOIN received r ON r.ma_cn=b.ma_cn AND r.ma_nl=i.ma_nl
                    LEFT JOIN consumed c ON c.ma_cn=b.ma_cn AND c.ma_nl=i.ma_nl
                """).fetchall()
                stock = {(r["branch_id"], r["ingredient_id"]): r for r in operation(client, "inventory.list_stock")}
                assert len(stock) == len(independent)
                for branch, ingredient, unit, received, consumed, remaining in independent:
                    row = stock[(branch, ingredient)]
                    assert row["unit"] == unit
                    assert (Decimal(row["quantity_received"]), Decimal(row["quantity_consumed"]), Decimal(row["quantity_remaining"])) == (received, consumed, remaining), (branch, ingredient, row)
                expected_flow = {}
                # Analytics gộp các chi nhánh theo (ingredient_id, unit), không
                # cộng số lượng của các nguyên liệu/đơn vị khác nhau.
                for _, ingredient, unit, received, consumed, remaining in independent:
                    key = (ingredient, unit)
                    old = expected_flow.get(key, (Decimal(0), Decimal(0), Decimal(0)))
                    expected_flow[key] = tuple(a + b for a, b in zip(old, (received, consumed, remaining)))
                flow = operation(client, "analytics.inventory_flow")
                actual_flow = {(r["ingredient_id"], r["unit"]): (Decimal(r["received"]), Decimal(r["consumed"]), Decimal(r["remaining"])) for r in flow}
                assert actual_flow == expected_flow, (actual_flow, expected_flow)
                future = (date.today() + timedelta(days=2)).isoformat()
                # Kỳ tương lai không phát sinh nhập/tiêu hao nhưng tồn cuối kỳ
                # vẫn chứa toàn bộ số dư có trước date_from.
                future_flow = operation(client, "analytics.inventory_flow", {"date_from": future})
                assert {(r["ingredient_id"], r["unit"]): (Decimal(r["received"]), Decimal(r["consumed"]), Decimal(r["remaining"])) for r in future_flow} == {
                    key: (Decimal(0), Decimal(0), value[2]) for key, value in expected_flow.items()
                }
                low = scalar(connection, """
                    SELECT count(*) FROM (
                      SELECT b.ma_cn, i.ma_nl, coalesce(r.qty,0)-coalesce(c.qty,0) AS remaining
                      FROM chi_nhanh b CROSS JOIN nguyen_lieu i
                      LEFT JOIN (SELECT p.ma_cn,l.ma_nl,sum(l.so_luong_nhap) qty FROM phieu_nhap p JOIN chi_tiet_nhap l USING(so_phieu) GROUP BY 1,2) r ON r.ma_cn=b.ma_cn AND r.ma_nl=i.ma_nl
                      LEFT JOIN (SELECT d.ma_cn,x.ma_nl,sum(l.so_luong*x.dinh_luong) qty FROM don_hang d JOIN dong_don l USING(ma_don) JOIN cong_thuc x ON x.ma_sp=l.ma_sp WHERE d.trang_thai_don='HOAN_TAT' GROUP BY 1,2) c ON c.ma_cn=b.ma_cn AND c.ma_nl=i.ma_nl
                    ) s LEFT JOIN ton t USING(ma_cn,ma_nl) WHERE s.remaining<coalesce(t.nguong_toi_thieu,0)
                """)
                assert low == int(dashboard["low_stock_count"]) == len(operation(client, "inventory.low_stock"))
                by_unit = {}
                for (_, unit), values in expected_flow.items():
                    old = by_unit.get(unit, (Decimal(0), Decimal(0), Decimal(0)))
                    by_unit[unit] = tuple(a + b for a, b in zip(old, values))
                print(f"STOCK/FLOW: PASS {len(stock)} branch/ingredient pairs; {len(expected_flow)} ingredients; by_unit={by_unit}; low={low}")
                for ingredient in ("NL_DEMO_01", "NL_DEMO_04"):
                    key = next(key for key in expected_flow if key[0] == ingredient)
                    print(f"INGREDIENT {key}: received/consumed/remaining={expected_flow[key]}")

                missing_recipe = scalar(connection, "SELECT count(*) FROM dong_don d WHERE NOT EXISTS (SELECT 1 FROM cong_thuc c WHERE c.ma_sp=d.ma_sp)")
                invalid_topping = scalar(connection, """
                    SELECT count(*) FROM dong_don d JOIN san_pham p ON p.ma_sp=d.ma_sp
                    LEFT JOIN dong_don parent ON parent.ma_don=d.ma_don AND parent.so_dong=d.so_dong_cha
                    LEFT JOIN san_pham pp ON pp.ma_sp=parent.ma_sp
                    WHERE (p.loai_sp='TOPPING') IS DISTINCT FROM (d.so_dong_cha IS NOT NULL)
                       OR (d.so_dong_cha IS NOT NULL AND (parent.so_dong IS NULL OR pp.loai_sp='TOPPING'))
                """)
                inconsistent = scalar(connection, """
                    SELECT count(*) FROM don_hang WHERE
                    (trang_thai_tt='DA_THANH_TOAN' AND (phuong_thuc_tt IS NULL OR thoi_diem_tt IS NULL OR trang_thai_don IN ('NHAP','HUY')))
                    OR (trang_thai_tt='CHUA_THANH_TOAN' AND (phuong_thuc_tt IS NOT NULL OR thoi_diem_tt IS NOT NULL OR trang_thai_don IN ('DANG_CHE_BIEN','HOAN_TAT')))
                """)
                assert (missing_recipe, invalid_topping, inconsistent) == (0, 0, 0)
                print(f"INTEGRITY: PASS missing_recipe={missing_recipe} invalid_topping={invalid_topping} inconsistent_orders={inconsistent}")

                # Thống kê mới giúp kế hoạch truy vấn phản ánh tập mẫu 60 đơn; EXPLAIN chỉ
                # mô tả tập nhỏ này, không chứng minh khả năng chịu tải thực tế.
                connection.execute("ANALYZE")
                explain(connection, "orders", "SELECT * FROM don_hang WHERE ma_cn=%s AND thoi_diem_tao >= now()-interval '30 days' ORDER BY thoi_diem_tao DESC", ("CN_DEMO_1",))
                explain(connection, "order_detail", "SELECT * FROM don_hang d JOIN dong_don l USING(ma_don) WHERE d.ma_don=%s", ("DEMO0001",))
                explain(connection, "stock", "SELECT * FROM vw_inventory_stock WHERE branch_id=%s", ("CN_DEMO_1",))
                explain(connection, "merchandise_before_discount", "SELECT date(thoi_diem_tt AT TIME ZONE 'Asia/Ho_Chi_Minh'),ma_cn,sum(l.so_luong*l.don_gia_chot) FROM don_hang d JOIN dong_don l USING(ma_don) WHERE trang_thai_tt='DA_THANH_TOAN' GROUP BY 1,2", ())
                explain(connection, "management_tree", (ROOT / "database/modules/hr_analytics/queries/management_tree.sql").read_text(encoding="utf-8"), {"employee_id": None})
            print("MVP SQL ACCEPTANCE: PASS")
        finally:
            # Schema tên ngẫu nhiên chỉ chứa dữ liệu của lần chạy này; luôn dọn khi
            # phép kiểm hoặc API trình duyệt phía trên thất bại.
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


if __name__ == "__main__":
    main()
