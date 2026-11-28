from pathlib import Path
import json
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from app.api import pending, system
from app.config import settings
from app.db.registry import operation_data

ROOT = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(ROOT / "templates"))
app = FastAPI(title="Food & Beverage Chain Management", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
app.include_router(system.router)
app.include_router(pending.router)

@app.get("/", response_class=HTMLResponse)
@app.get("/{page}", response_class=HTMLResponse)
def page(request: Request, page: str = "dashboard"):
    allowed = {"dashboard", "sales", "orders", "inventory", "products", "employees", "analytics", "sql-status"}
    if page not in allowed:
        return HTMLResponse("Không tìm thấy trang", 404)
    sample = json.loads((ROOT / "preview" / "sample_data.json").read_text(encoding="utf-8"))
    return templates.TemplateResponse(request, "page.html", {"page": page, "mode": settings.app_mode, "operations": operation_data(), "sample": sample})
