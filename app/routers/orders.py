"""Order history + detail, including the HTMX status-polling partial that tracks
the Saga through to CONFIRMED / FAILED."""
from __future__ import annotations

from fastapi import APIRouter
from starlette.exceptions import HTTPException
from starlette.requests import Request

from .. import catalog, services
from ..config import get_settings
from ..web import render

router = APIRouter(prefix="/orders")


@router.get("")
async def list_orders(request: Request):
    if not services.current_user(request):
        raise services.NeedsLogin()
    settings = get_settings()
    orders = await services.list_orders(settings, request)
    return render(request, "orders.html", {"orders": orders})


@router.get("/{order_id}")
async def order_detail(request: Request, order_id: str, new: int = 0):
    if not services.current_user(request):
        raise services.NeedsLogin()
    settings = get_settings()
    order = await services.get_order(settings, request, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    payment = await services.get_payment_for_order(settings, request, order_id)
    return render(request, "order_detail.html", {
        "order": _decorate(order),
        "payment": payment,
        "just_placed": bool(new),
    })


@router.get("/{order_id}/status")
async def order_status(request: Request, order_id: str):
    """HTMX partial: the live status card. Polls itself until the order settles."""
    if not services.current_user(request):
        raise services.NeedsLogin()
    settings = get_settings()
    order = await services.get_order(settings, request, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    payment = await services.get_payment_for_order(settings, request, order_id)
    return render(request, "partials/order_status.html", {
        "order": _decorate(order),
        "payment": payment,
    })


def _decorate(order: dict) -> dict:
    """Attach the catalog product to each line for richer rendering."""
    for line in order.get("lines", []):
        line["product"] = catalog.by_sku(line.get("sku"))
    return order
