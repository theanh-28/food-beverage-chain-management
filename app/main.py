"""Khởi tạo FastAPI, route SQL và các trang Jinja của MVP."""

import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api import operations, system
from app.config import settings
from app.db.registry import operation_data

ROOT = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(ROOT / "templates"))
app = FastAPI(title="Food & Beverage Chain Management", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
app.include_router(system.router)
app.include_router(operations.router)

PAGES = {
    "dashboard": "Tổng quan",
    "sales": "Bán hàng",
    "orders": "Đơn hàng",
    "inventory": "Nhập hàng và tồn kho",
    "products": "Sản phẩm và nguyên liệu",
    "employees": "Chi nhánh và nhân sự",
    "analytics": "Thống kê",
    "sql-status": "Trạng thái SQL",
}


@app.get("/", response_class=HTMLResponse)
@app.get("/{page}", response_class=HTMLResponse)
def page(request: Request, page: str = "dashboard"):
    """Chọn template theo nhóm trang; Preview Mode chỉ đọc dữ liệu mẫu."""

    if page not in PAGES:
        return HTMLResponse("Không tìm thấy trang", status_code=404)
    preview_data = None
    if settings.app_mode == "preview":
        preview_data = json.loads((ROOT / "preview" / "sample_data.json").read_text(encoding="utf-8"))
    return templates.TemplateResponse(
        request,
        "management.html" if page in {"employees", "products"} else "workflow.html" if page in {"inventory", "sales", "orders", "dashboard", "analytics"} else "page.html",
        {"page": page, "title": PAGES[page], "mode": settings.app_mode, "operations": operation_data(), "preview_data": preview_data},
    )
