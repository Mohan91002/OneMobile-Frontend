"""Authentication routes: login / logout against Keycloak (or the demo store)."""
from __future__ import annotations

from fastapi import APIRouter, Form
from starlette.requests import Request

from .. import demo, services
from ..config import get_settings
from ..web import flash, redirect, render

router = APIRouter()


def _safe_next(nxt: str | None) -> str:
    # Only allow same-site, path-only redirects (defend against open redirect).
    if nxt and nxt.startswith("/") and not nxt.startswith("//"):
        return nxt
    return "/"


@router.get("/login")
def login_form(request: Request, next: str | None = None):
    if services.current_user(request):
        return redirect(_safe_next(next))
    settings = get_settings()
    return render(request, "login.html", {
        "next": _safe_next(next),
        "demo_users": demo.demo_credentials() if settings.allow_demo_fallback else [],
        "error": None,
    })


@router.post("/login")
async def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next: str = Form("/"),
):
    settings = get_settings()
    error = await services.do_login(settings, request, username, password)
    if error:
        return render(request, "login.html", {
            "next": _safe_next(next),
            "demo_users": demo.demo_credentials() if settings.allow_demo_fallback else [],
            "error": error,
            "username": username,
        }, status_code=401)
    user = services.current_user(request)
    flash(request, f"Welcome back, {user['name'].split()[0]}!", "success")
    return redirect(_safe_next(next))


@router.post("/logout")
def logout(request: Request):
    services.logout(request)
    flash(request, "You've been signed out.", "info")
    return redirect("/")
