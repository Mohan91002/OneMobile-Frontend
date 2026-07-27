"""Account: view/update the caller's profile and add addresses (User Service)."""
from __future__ import annotations

from fastapi import APIRouter, Form
from starlette.requests import Request

from .. import services
from ..config import get_settings
from ..web import flash, redirect, render

router = APIRouter(prefix="/account")


@router.get("")
async def account_page(request: Request):
    if not services.current_user(request):
        raise services.NeedsLogin()
    settings = get_settings()
    profile = await services.get_profile(settings, request)
    return render(request, "account.html", {"profile": profile})


@router.post("/profile")
async def update_profile(request: Request, full_name: str = Form(...)):
    if not services.current_user(request):
        raise services.NeedsLogin()
    settings = get_settings()
    await services.update_profile(settings, request, full_name.strip())
    flash(request, "Profile updated.", "success")
    return redirect("/account")


@router.post("/address")
async def add_address(
    request: Request,
    label: str = Form("Home"),
    line1: str = Form(...),
    line2: str = Form(""),
    city: str = Form(...),
    state: str = Form(""),
    postal_code: str = Form(...),
    country: str = Form(...),
):
    if not services.current_user(request):
        raise services.NeedsLogin()
    settings = get_settings()
    address = {
        "label": label, "line1": line1, "line2": line2, "city": city,
        "state": state, "postalCode": postal_code, "country": country,
    }
    await services.add_address(settings, request, address)
    flash(request, "Address added.", "success")
    return redirect("/account")
