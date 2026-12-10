"""Kiểm danh mục, phiếu nhập nguyên tử, công thức, khóa cạnh tranh và tồn kho."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.db import connection, registry
from app.main import app

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "database/modules/inventory"


@pytest.fixture
def inventory(database_url, monkeypatch):
    """API thật, migration và dữ liệu nằm trong schema riêng của từng test."""
    schema = "inventory_test_" + uuid4().hex
    url = make_conninfo(database_url, options=f"-csearch_path={schema}")
    with psycopg.connect(database_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            with psycopg.connect(url) as conn:
                for path in sorted((ROOT / "database/migrations").glob("00[1-3]_*.sql")):
                    conn.execute(path.read_text())
                conn.execute((MODULE / "inventory_objects.sql").read_text())
                conn.execute((MODULE / "tests/fixture.sql").read_text())
            monkeypatch.setattr(connection, "settings", replace(connection.settings, database_url=url))
            monkeypatch.setattr(registry, "OPERATIONS", tuple(
                replace(op, status="IMPLEMENTED") if op.module == "inventory" else op
                for op in registry.OPERATIONS
            ))
            client = TestClient(app)

            def run(name, *, expected=200, **params):
                res = client.post("/api/operations/inventory." + name, json={"params": params})
                assert res.status_code == expected, res.text
                return res.json().get("rows", [])

            yield run, url
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def ingredient(run, code):
    run("save_ingredient", ingredient=dict(ingredient_id=code, name=code, unit="g", status="DANG_DUNG"))


def product(run, code, kind="DO_UONG"):
    run("save_product", product=dict(product_id=code, name=code, size="M", type=kind,
                                     price=15, status="DANG_BAN"))


def supplier(run):
    run("save_supplier", supplier=dict(supplier_id="NCC1", name="NCC", phone="01234",
                                       address="HN", email="test@example.test", status="HOP_TAC"))


def assert_receipt_detail_lines(detail_lines, created_lines):
    assert [
        {key: value for key, value in line.items() if key != "line_amount"}
        for line in detail_lines
    ] == created_lines
    for line in detail_lines:
        assert Decimal(line["line_amount"]) == (
            Decimal(line["quantity"]) * Decimal(line["unit_price"])
        )


def test_catalog(inventory):
    run, _ = inventory
    ingredient(run, "NL1")
    product(run, "SP1")
    supplier(run)
    run("save_supplier", supplier={"supplier_id": "NCC1", "email": None})
    assert run("list_suppliers")[0]["phone"] == "01234"
    assert run("list_suppliers")[0]["email"] is None
    run("save_supplier", supplier={"supplier_id": "NCC1", "phone": None}, expected=422)
    run("save_product", product={"product_id": "SP1", "price": -1}, expected=400)
    run("save_product", product={"product_id": "SP1", "typo": 1}, expected=400)
    assert run("list_products", status="NGUNG_BAN") == []
    assert run("list_ingredients")[0]["unit"] == "g"
    run("save_recipe", product_id="SP1", lines=[], expected=400)
    line = {"ingredient_id": "NL1", "quantity": 2}
    run("save_recipe", product_id="SP1", lines=[line])
    run("save_recipe", product_id="SP1", lines=[line, line], expected=409)
    run("save_recipe", product_id="SP1", lines=[dict(line, quantity=-1)], expected=400)
    assert run("product_detail", product_id="SP1")[0]["quantity"] == "2.000"
    run("save_ingredient", ingredient={"ingredient_id": "NL1", "unit": "kg"}, expected=400)


def test_receipts_and_stock(inventory):
    run, url = inventory
    ingredient(run, "NL1")
    ingredient(run, "NL2")
    supplier(run)
    receipt = dict(supplier_id="NCC1", branch_id="CN1", employee_id="NV1",
                   received_at="2026-11-01T01:00:00Z")
    line = {"ingredient_id": "NL1", "quantity": 10, "unit_price": 3}
    for lines, status in [([], 400), ([line, line], 409), ([dict(line, quantity=0)], 400),
                          ([dict(line, unit_price=-1)], 400), ([dict(line, ingredient_id="MISSING")], 409)]:
        run("create_receipt", receipt=receipt, lines=lines, expected=status)
    for change in [dict(employee_id="NV2"), dict(branch_id="CN2"), dict(received_at="tomorrow"),
                   dict(received_at="2026-02-30T08:00+07"), dict(received_at="2026-11-01T09:00+07")]:
        run("create_receipt", receipt=dict(receipt, **change), lines=[line], expected=400)
    assert run("list_receipts") == []
    h = run("create_receipt", receipt=receipt, lines=[line, dict(line, ingredient_id="NL2")])[0]
    assert h["line_count"] == 2
    assert_receipt_detail_lines(
        run("receipt_detail", receipt_id=h["receipt_id"])[0]["lines"], h["lines"]
    )
    assert len(run("list_receipts", branch_id="CN1", date_from="2026-11-01", date_to="2026-11-01")) == 1
    assert run("list_receipts", date_from="2026-11-02") == []
    for code, kind in [("SP1", "DO_UONG"), ("SP2", "TOPPING")]:
        product(run, code, kind)
    with psycopg.connect(url) as conn:
        conn.execute("""INSERT INTO don_hang(ma_don,thoi_diem_tao,so_phuc_vu,kenh_ban,trang_thai_don,ma_cn,ma_nv_lap)
                        VALUES ('D1','2026-11-01 17:01+00',1,'TAI_CHO','HOAN_TAT','CN1','NV1'),
                               ('D2','2026-11-02 10:00+07',2,'TAI_CHO','NHAP','CN1','NV1')""")
        with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
            conn.execute("INSERT INTO dong_don VALUES ('D1',1,'SP1',1,15,NULL,NULL)")
    run("save_recipe", product_id="SP1", lines=[dict(ingredient_id="NL1", quantity=3)])
    run("save_recipe", product_id="SP2", lines=[dict(ingredient_id="NL1", quantity=1.5)])
    with psycopg.connect(url) as conn:
        conn.execute("""INSERT INTO dong_don VALUES ('D1',1,'SP1',1,15,NULL,NULL),
                        ('D1',2,'SP2',2,4,NULL,1), ('D2',1,'SP1',1,15,NULL,NULL)""")
    run("save_recipe", product_id="SP1", lines=[dict(ingredient_id="NL1", quantity=8)], expected=400)
    run("save_product", product=dict(product_id="SP1", type="TOPPING"), expected=400)
    run("save_product", product=dict(product_id="SP1", price=30))
    run("update_threshold", branch_id="CN1", ingredient_id="NL1", minimum_threshold=4)
    run("update_threshold", branch_id="CN1", ingredient_id="NL1", minimum_threshold=-0.0001, expected=400)
    assert run("low_stock") == []
    run("update_threshold", branch_id="CN1", ingredient_id="NL1", minimum_threshold=5)
    stock = run("list_stock", branch_id="CN1")
    assert len(stock) == 2
    assert stock[0]["quantity_received"] == "10.000" and stock[0]["quantity_consumed"] == "6.000"
    assert stock[0]["quantity_remaining"] == "4.000" and stock[0]["unit"] == "g"
    assert run("low_stock", branch_id="CN1") == [stock[0]]
    assert run("list_stock", branch_id="CN2") == []
    with psycopg.connect(url) as conn:
        values = conn.execute("""SELECT received, consumed, remaining FROM
            fn_calculate_inventory('CN1','2026-11-02','2026-11-02') WHERE ingredient_id='NL1'""").fetchone()
        assert values == (0, 6, 4)
        for start, end, expected in [
            (None, "2026-11-01", (10, 0, 10)),
            ("2026-11-02", None, (0, 6, 4)),
        ]:
            amounts = conn.execute("""SELECT received, consumed, remaining FROM
                fn_calculate_inventory('CN1', %s, %s) WHERE ingredient_id='NL1'""",
                                   (start, end)).fetchone()
            assert amounts == expected
        assert conn.execute("SELECT don_gia_chot FROM dong_don WHERE ma_don='D1' AND so_dong=1").fetchone() == (15,)


def test_input_limits_and_receipt_rollback(inventory):
    run, _ = inventory
    product(run, "SP1")
    maximum_name = "Đ" * 160
    run("save_product", product={"product_id": "SP1", "name": maximum_name})
    for change in [{"name": maximum_name + "x"}, {"price": 10**12}]:
        run("save_product", product={"product_id": "SP1", **change}, expected=400)
    row = run("list_products")[0]
    assert (row["name"], row["price"]) == (maximum_name, "15.00")

    supplier(run)
    ingredient(run, "NL1")
    ingredient(run, "NL2")
    line = dict(ingredient_id="NL1", quantity=1, unit_price=10)
    receipt = dict(supplier_id="NCC1", branch_id="CN1", employee_id="NV1",
                   received_at="2026-11-01T08:00+07")
    saved = run("create_receipt", receipt=receipt, lines=[line])[0]
    for change in [{"quantity": 10**11}, {"unit_price": 10**12}]:
        invalid = dict(line, ingredient_id="NL2", **change)
        run("create_receipt", receipt=receipt, lines=[line, invalid], expected=400)
    assert [r["receipt_id"] for r in run("list_receipts")] == [saved["receipt_id"]]
    assert_receipt_detail_lines(
        run("receipt_detail", receipt_id=saved["receipt_id"])[0]["lines"], saved["lines"]
    )
    run("update_threshold", branch_id="CN1", ingredient_id="NL1",
        minimum_threshold="99999999999.9995", expected=400)


@pytest.mark.parametrize("sale_first", [True, False], ids=["sale-first", "recipe-first"])
def test_first_sale_and_recipe_lock(inventory, sale_first):
    """Writer giữ khóa sản phẩm; waiter chờ, rồi công thức hoặc lần bán đầu thắng theo thứ tự commit."""

    run, url = inventory
    product(run, "SP1")
    ingredient(run, "NL1")
    ingredient(run, "NL2")
    run("save_recipe", product_id="SP1", lines=[dict(ingredient_id="NL1", quantity=2)])
    with psycopg.connect(url) as setup:
        setup.execute("""INSERT INTO don_hang
            (ma_don,thoi_diem_tao,so_phuc_vu,kenh_ban,trang_thai_don,ma_cn,ma_nv_lap)
            VALUES ('D1',now(),1,'TAI_CHO','HOAN_TAT','CN1','NV1')""")
    sale = "INSERT INTO dong_don VALUES ('D1',1,'SP1',1,15,NULL,NULL)"
    recipe = """SELECT * FROM fn_inventory_save_recipe('SP1',
        '[{"ingredient_id":"NL1","quantity":4},{"ingredient_id":"NL2","quantity":3}]')"""
    first, second = (sale, recipe) if sale_first else (recipe, sale)
    with psycopg.connect(url) as writer, psycopg.connect(url) as waiter:
        writer.execute(first)
        waiter.execute("SET LOCAL statement_timeout = '10s'")
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(waiter.execute, second)
            try:
                deadline = monotonic() + 5
                while True:
                    blockers = writer.execute("SELECT pg_blocking_pids(%s)",
                                              (waiter.info.backend_pid,)).fetchone()[0]
                    if writer.info.backend_pid in blockers:
                        break
                    assert not future.done() and monotonic() < deadline, "Thiếu khóa giữa Sales và Inventory"
                    sleep(0.01)
            finally:
                writer.commit()
            if sale_first:
                with pytest.raises(psycopg.errors.RaiseException, match="đã có dòng đơn"):
                    future.result(timeout=5)
                waiter.rollback()
            else:
                future.result(timeout=5)
    consumed = {row["ingredient_id"]: row["quantity_consumed"] for row in run("list_stock")}
    assert consumed == ({"NL1": "2.000"} if sale_first else {"NL1": "4.000", "NL2": "3.000"})


def test_history_and_configured_threshold(inventory):
    run, _ = inventory
    supplier(run)
    ingredient(run, "NL1")
    product(run, "SP1")
    run("save_recipe", product_id="SP1", lines=[dict(ingredient_id="NL1", quantity=1)])
    receipt = dict(supplier_id="NCC1", branch_id="CN1", employee_id="NV1",
                   received_at="2026-11-01T08:00+07")
    saved = run("create_receipt", receipt=receipt,
                lines=[dict(ingredient_id="NL1", quantity=5, unit_price=2)])[0]
    assert run("low_stock") == []  # Tồn dương, chưa đặt ngưỡng.
    active_line = dict(ingredient_id="NL1", quantity=1, unit_price=2)
    run("save_supplier", supplier={"supplier_id": "NCC1", "status": "NGUNG_HOP_TAC"})
    run("create_receipt", receipt=receipt, lines=[active_line], expected=400)
    run("save_supplier", supplier={"supplier_id": "NCC1", "status": "HOP_TAC"})
    ingredient(run, "NL2")
    run("save_ingredient", ingredient={"ingredient_id": "NL1", "status": "NGUNG_DUNG"})
    run("create_receipt", receipt=receipt,
        lines=[dict(active_line, ingredient_id="NL2"), active_line], expected=400)
    assert [r["receipt_id"] for r in run("list_receipts")] == [saved["receipt_id"]]
    assert_receipt_detail_lines(
        run("receipt_detail", receipt_id=saved["receipt_id"])[0]["lines"], saved["lines"]
    )
    assert run("product_detail", product_id="SP1")[0]["quantity"] == "1.000"
    for threshold, below in [(0, False), (5, False), (6, True)]:
        run("update_threshold", branch_id="CN1", ingredient_id="NL1", minimum_threshold=threshold)
        assert run("list_stock", branch_id="CN1")[0]["below_threshold"] is below


def test_negative_stock_without_configured_threshold(inventory):
    run, url = inventory
    ingredient(run, "NL1")
    product(run, "SP1")
    run("save_recipe", product_id="SP1", lines=[dict(ingredient_id="NL1", quantity=3)])
    with psycopg.connect(url) as conn:
        conn.execute("""INSERT INTO don_hang
            (ma_don,thoi_diem_tao,so_phuc_vu,kenh_ban,trang_thai_don,ma_cn,ma_nv_lap)
            VALUES ('D1',now(),1,'TAI_CHO','HOAN_TAT','CN1','NV1')""")
        conn.execute("INSERT INTO dong_don VALUES ('D1',1,'SP1',1,15,NULL,NULL)")
    for configured in [False, True]:
        if configured:
            run("update_threshold", branch_id="CN1", ingredient_id="NL1", minimum_threshold=0)
        row, = run("low_stock", branch_id="CN1")
        expected_threshold = "0.000" if configured else "0"
        assert (
            row["ingredient_id"], row["quantity_remaining"], row["minimum_threshold"]
        ) == ("NL1", "-3.000", expected_threshold)
        with psycopg.connect(url) as conn:
            assert conn.execute("SELECT count(*) FROM ton").fetchone()[0] == int(configured)


def test_inventory_sales_hr_end_to_end(inventory, monkeypatch):
    """Dùng SQL của cả ba module trong worktree tích hợp (xem README Inventory)."""
    objects = ROOT / "database/modules"
    sales = objects / "sales/sales_objects.sql"
    hr = objects / "hr_analytics/hr_objects.sql"
    if not (sales.exists() and hr.exists()):
        pytest.skip("Cần ghép SQL Sales và HR vào worktree kiểm thử")

    run, url = inventory
    with psycopg.connect(url) as conn:
        conn.execute("DROP FUNCTION fn_check_employee_permission(text,text,text,timestamptz)")
        conn.execute(sales.read_text())
        conn.execute(hr.read_text())
        conn.execute("INSERT INTO nhan_vien_quyen VALUES ('NV1','SELL'), ('NV1','NHAP_HANG')")
        conn.execute("""INSERT INTO phan_cong
            SELECT 'NV1', n + 2, (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date + n,
                   '00:00'::time, '24:00'::time, 'Bán và nhập', 'CN1'
            FROM generate_series(0,1) AS n""")
        moment = conn.execute("SELECT now()").fetchone()[0].isoformat()
    monkeypatch.setattr(registry, "OPERATIONS", tuple(
        replace(op, status="IMPLEMENTED") if op.module in {"sales", "hr_analytics"} else op
        for op in registry.OPERATIONS
    ))
    client = TestClient(app)

    def call(operation, *, expected=200, **params):
        response = client.post("/api/operations/" + operation, json={"params": params})
        assert response.status_code == expected, response.text
        if expected == 200:
            return response.json()["rows"][0]

    supplier(run)
    ingredient(run, "NL1")
    product(run, "SP1")
    product(run, "TP1", "TOPPING")
    receipt = dict(supplier_id="NCC1", branch_id="CN1", received_at=moment)
    lines = [dict(ingredient_id="NL1", quantity=1, unit_price=2)]
    run("create_receipt", receipt=dict(receipt, employee_id="NV2"), lines=lines, expected=400)
    run("create_receipt", receipt=dict(receipt, employee_id="NV1"), lines=lines)
    order = call("sales.create_draft", branch_id="CN1", employee_id="NV1", sales_channel="TAI_CHO",
                 customer=None)["order_id"]
    line = dict(order_id=order, product_id="SP1", quantity=1, note=None, parent_line=None)
    call("sales.add_line", **line, expected=400)
    for code, amount in [("SP1", 2), ("TP1", 1)]:
        run("save_recipe", product_id=code, lines=[dict(ingredient_id="NL1", quantity=amount)])
    parent = call("sales.add_line", **line)["line_no"]
    call("sales.add_line", **dict(line, product_id="TP1", quantity=2, parent_line=parent))
    run("save_recipe", product_id="SP1", lines=[dict(ingredient_id="NL1", quantity=3)], expected=400)
    call("sales.update_order", order_id=order, discount_type="SO_TIEN", discount_value=5,
         customer=None, sales_channel=None)
    call("sales.confirm_order", order_id=order, employee_id="NV1")
    call("sales.pay_order", order_id=order, payment_method="TIEN_MAT", reference=None)
    for status, remaining in [("DANG_CHE_BIEN", 1), ("HOAN_TAT", -3)]:
        call("sales.change_status", order_id=order, status=status, employee_id="NV1")
        stock, = run("list_stock", branch_id="CN1")
        assert stock["quantity_remaining"] == f"{remaining:.3f}"
        alerts = run("low_stock", branch_id="CN1")
        dashboard = call("analytics.dashboard", branch_id="CN1", date_from=None, date_to=None)
        assert dashboard["low_stock_count"] == len(alerts) == int(remaining < 0)
        assert dashboard["revenue"] == "40.00"  # (1 món + 2 topping) × 15 − 5
