"""Checkout: review the bag, choose a demo payment method, place the order via
the Order Service (or the demo Saga)."""
from __future__ import annotations

from fastapi import APIRouter, Form
from starlette.requests import Request

from .. import cart as cart_svc
from .. import services
from ..config import get_settings
from ..web import flash, redirect, render

router = APIRouter()

# Demo payment instruments. The token is what the backend Order/Payment services
# receive as `paymentMethodToken`; *_decline_* deterministically fails the Saga.
PAYMENT_METHODS = [
    {"token": "pm_visa_demo", "label": "Visa •••• 4242", "brand": "Visa", "outcome": "approves"},
    {"token": "pm_mastercard_demo", "label": "Mastercard •••• 5555", "brand": "Mastercard", "outcome": "approves"},
    {"token": "pm_decline_demo", "label": "Visa •••• 0002 (always declines)", "brand": "Visa", "outcome": "declines"},
]


async def _addresses(settings, request) -> list[dict]:
    try:
        profile = await services.get_profile(settings, request)
        return profile.get("addresses", []) or []
    except Exception:
        return []


@router.get("/checkout")
async def checkout_page(request: Request):
    if not services.current_user(request):
        raise services.NeedsLogin()
    view = cart_svc.view(request)
    if view["empty"]:
        flash(request, "Your bag is empty — add a device to check out.", "info")
        return redirect("/catalog")
    settings = get_settings()
    return render(request, "checkout.html", {
        "cart": view,
        "payment_methods": PAYMENT_METHODS,
        "addresses": await _addresses(settings, request),
    })


@router.post("/checkout")
async def place_order(request: Request, payment_method_token: str = Form(...)):
    if not services.current_user(request):
        raise services.NeedsLogin()
    view = cart_svc.view(request)
    if view["empty"]:
        flash(request, "Your bag is empty.", "info")
        return redirect("/catalog")

    settings = get_settings()
    payload = cart_svc.to_order_payload(request, payment_method_token, view["currency"])
    order = await services.place_order(settings, request, payload)

    cart_svc.clear(request)
    order_id = order.get("orderId")
    flash(request, "Order placed! We're processing your payment.", "success")
    return redirect(f"/orders/{order_id}?new=1")
