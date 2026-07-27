"""Shared web plumbing: the Jinja environment, a ``render`` helper that injects
common context (user, cart count, flash messages) and small request utilities.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fastapi.templating import Jinja2Templates
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse

from . import cart, catalog, presentation, services
from .config import get_settings

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


# --- Jinja globals & filters ------------------------------------------------
def _fmt_dt(value) -> str:
    if not value:
        return ""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return value
    return value.strftime("%b %d, %Y · %I:%M %p").replace(" 0", " ")


templates.env.globals.update(
    settings=get_settings(),
    brands=catalog.BRANDS,
    ORDER_FLOW=presentation.ORDER_FLOW,
    order_status_meta=presentation.order_status_meta,
    payment_status_meta=presentation.payment_status_meta,
    order_progress=presentation.order_progress,
    is_live_order=presentation.is_live_order,
)
templates.env.filters["money"] = presentation.money
templates.env.filters["dt"] = _fmt_dt


# --- Flash messages (one-shot, session-backed) ------------------------------
def flash(request: Request, message: str, level: str = "info") -> None:
    request.session.setdefault("_flash", []).append({"level": level, "message": message})


def _pop_flashes(request: Request) -> list[dict]:
    messages = request.session.pop("_flash", [])
    return messages


# --- Rendering --------------------------------------------------------------
def render(request: Request, template: str, ctx: dict | None = None, status_code: int = 200) -> HTMLResponse:
    settings = get_settings()
    base = {
        "request": request,
        "user": services.current_user(request),
        "cart_count": cart.count(request),
        "is_demo": services.is_demo_session(request) or settings.is_demo,
        "flashes": _pop_flashes(request),
        "current_path": request.url.path,
    }
    if ctx:
        base.update(ctx)
    return templates.TemplateResponse(request, template, base, status_code=status_code)


def redirect(url: str, status_code: int = 303) -> RedirectResponse:
    return RedirectResponse(url, status_code=status_code)


def is_htmx(request: Request) -> bool:
    return request.headers.get("HX-Request") == "true"


def back_url(request: Request, fallback: str = "/") -> str:
    ref = request.headers.get("referer")
    return ref or fallback
