"""Kiểm luồng MVP bằng browser thật trên database CI đã seed riêng."""

from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo
import os
import subprocess
import sys
import time

import psycopg
from playwright.sync_api import sync_playwright, expect


ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8000"


def wait_ready():
    """Chỉ mở Chromium sau khi FastAPI xác nhận schema nghiệp vụ đã sẵn sàng."""

    for _ in range(60):
        try:
            with urlopen(BASE + "/ready", timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.5)
    raise AssertionError("FastAPI /ready did not become ready")


def api(page, name, params=None):
    """Đọc dữ liệu chính thức qua API để đối chiếu thao tác trên browser."""

    response = page.request.post(BASE + "/api/operations/" + name, data={"params": params or {}})
    assert response.ok, (name, response.text())
    return response.json()["rows"]


def main():
    """Chạy smoke với timezone browser khác Việt Nam và dọn tiến trình thử nghiệm."""

    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"], cwd=ROOT, env=os.environ.copy())
    try:
        wait_ready()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            # Trình duyệt cố ý dùng New York để phát hiện mã đọc nhầm múi giờ
            # của hệ điều hành thay cho giờ nghiệp vụ Việt Nam.
            context = browser.new_context(timezone_id="America/New_York")
            page = context.new_page()
            page.set_default_timeout(15000)
            page.goto(BASE + "/")
            expect(page.locator("#dashboard-metrics")).to_contain_text("1.240.000")
            page.goto(BASE + "/employees")
            expect(page.locator("#branch-list")).to_contain_text("CN_DEMO_1")
            page.locator('[data-tab="staff"]').click()
            expect(page.locator("#employee-list")).to_contain_text("NV_DEMO_01")
            page.goto(BASE + "/products")
            expect(page.locator("#product-list")).to_contain_text("SP_DEMO_01")
            print("BROWSER dashboard/employees/products: PASS")

            page.goto(BASE + "/inventory")
            expect(page.locator("#supplier-list")).to_contain_text("NCC_DEMO_1")
            page.locator('[data-section="receipts"]').click()
            page.locator('[data-action="new-receipt"]').click()
            form = page.locator("#workflow-form")
            form.locator('[name="supplier_id"]').select_option("NCC_DEMO_1")
            form.locator('[name="branch_id"]').select_option("CN_DEMO_1")
            form.locator('[name="employee_id"]').select_option("NV_DEMO_01")
            vn_day = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date().isoformat()
            form.locator('[name="received_at"]').fill(vn_day + "T21:00")
            form.locator('[name="ingredient_id"]').first.select_option("NL_DEMO_01")
            form.locator('[name="quantity"]').first.fill("2")
            form.locator('[name="unit_price"]').first.fill("1000")
            form.locator('button[type="submit"]').click()
            expect(page.locator("#notice")).to_contain_text("Đã lưu")
            with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
                received = connection.execute("SELECT thoi_diem_nhap FROM phieu_nhap ORDER BY so_phieu DESC LIMIT 1").fetchone()[0]
            assert received.astimezone(timezone.utc).isoformat() == vn_day + "T14:00:00+00:00"
            print("BROWSER receipt/timezone: PASS")

            page.goto(BASE + "/sales")
            draft = page.locator("#draft-form")
            draft.locator('[name="branch_id"]').select_option("CN_DEMO_1")
            draft.locator('[name="employee_id"]').select_option("NV_DEMO_01")
            draft.locator('[name="sales_channel"]').select_option("GIAO_HANG")
            expect(draft.locator('[name="customer_name"]')).to_be_visible()
            draft.locator('[name="customer_name"]').fill("Khách browser")
            draft.locator('[name="customer_phone"]').fill("0900000000")
            draft.locator('[name="delivery_address"]').fill("Quận 1, TP HCM")
            draft.locator("button").click()
            expect(page.locator("#order-title")).to_contain_text("Đơn")
            order_id = page.locator("#order-title").inner_text().split()[-1]
            assert order_id and api(page, "sales.order_detail", {"order_id": order_id})[0]["customer"]["delivery_address"] == "Quận 1, TP HCM"

            page.locator("#order-actions button", has_text="Thêm món").click()
            form = page.locator("#workflow-form")
            form.locator('[name="product_id"]').select_option("SP_DEMO_01")
            form.locator('[name="quantity"]').fill("1")
            form.locator('button[type="submit"]').click()
            expect(page.locator("#order-lines tbody tr")).to_have_count(1)
            page.locator("#order-actions button", has_text="Thêm món").click()
            form.locator('[name="product_id"]').select_option("SP_DEMO_17")
            form.locator('[name="parent_line"]').select_option("1")
            form.locator('[name="quantity"]').fill("1")
            form.locator('button[type="submit"]').click()
            expect(page.locator("#order-lines tbody tr")).to_have_count(2)
            assert {line["product_id"] for line in api(page, "sales.order_detail", {"order_id": order_id})[0]["lines"]} == {"SP_DEMO_01", "SP_DEMO_17"}
            page.locator("#order-actions button", has_text="Xác nhận").click()
            page.locator("#order-actions button", has_text="Thanh toán").click()
            form.locator('[name="payment_method"]').select_option("TIEN_MAT")
            form.locator('button[type="submit"]').click()
            page.locator("#order-actions button", has_text="Chế biến").click()
            page.locator("#order-actions button", has_text="Hoàn tất").click()
            expect(page.locator("#order-summary")).to_contain_text("HOAN_TAT")
            detail = api(page, "sales.order_detail", {"order_id": order_id})[0]
            assert detail["order_status"] == "HOAN_TAT"
            assert float(api(page, "analytics.dashboard")[0]["revenue"]) == 1240000 + float(detail["amount_due"])
            stock = next(r for r in api(page, "inventory.list_stock") if r["branch_id"] == "CN_DEMO_1" and r["ingredient_id"] == "NL_DEMO_01")
            with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
                expected = connection.execute("""
                    SELECT coalesce((SELECT sum(l.so_luong_nhap) FROM phieu_nhap p JOIN chi_tiet_nhap l USING(so_phieu)
                        WHERE p.ma_cn='CN_DEMO_1' AND l.ma_nl='NL_DEMO_01'),0)
                      - coalesce((SELECT sum(l.so_luong*c.dinh_luong) FROM don_hang d JOIN dong_don l USING(ma_don)
                        JOIN cong_thuc c ON c.ma_sp=l.ma_sp WHERE d.ma_cn='CN_DEMO_1'
                        AND d.trang_thai_don='HOAN_TAT' AND c.ma_nl='NL_DEMO_01'),0)
                """).fetchone()[0]
            assert float(stock["quantity_remaining"]) == float(expected)
            print(f"BROWSER delivery/order lifecycle: PASS order={order_id}")

            page.goto(BASE + "/orders")
            page.locator("#order-list tr", has_text="DEMO0010").get_by_role("button", name="Chi tiết").click()
            page.locator("#order-actions button", has_text="Sửa khách").click()
            expect(page.locator("#workflow-editor")).to_be_visible()
            page.locator("#order-list tr", has_text="DEMO0016").get_by_role("button", name="Chi tiết").click()
            expect(page.locator("#workflow-editor")).to_be_hidden()
            page.locator("#workflow-form").evaluate("form => form.dispatchEvent(new Event('submit', {bubbles:true,cancelable:true}))")
            expect(page.locator("#notice")).to_contain_text("no longer valid")
            print("BROWSER editor A/B isolation: PASS")
            context.close()
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    main()
