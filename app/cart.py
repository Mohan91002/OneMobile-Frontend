"""Session-backed shopping cart.

The cart is stored as a compact ``[{"sku", "qty"}]`` list on the signed session
cookie; product details and prices are always re-resolved from the catalog at
read time so a price change can never be spoofed via the cookie.
"""
from __future__ import annotations

from starlette.requests import Request

from . import catalog

MAX_QTY = 10


def _raw(request: Request) -> list[dict]:
    return request.session.setdefault("cart", [])


def add(request: Request, sku: str, qty: int = 1) -> bool:
    if catalog.by_sku(sku) is None:
        return False
    cart = _raw(request)
    for line in cart:
        if line["sku"] == sku:
            line["qty"] = min(MAX_QTY, line["qty"] + qty)
            break
    else:
        cart.append({"sku": sku, "qty": max(1, min(MAX_QTY, qty))})
    request.session["cart"] = cart
    return True


def set_qty(request: Request, sku: str, qty: int) -> None:
    cart = _raw(request)
    if qty <= 0:
        cart = [l for l in cart if l["sku"] != sku]
    else:
        for line in cart:
            if line["sku"] == sku:
                line["qty"] = min(MAX_QTY, qty)
                break
    request.session["cart"] = cart


def remove(request: Request, sku: str) -> None:
    request.session["cart"] = [l for l in _raw(request) if l["sku"] != sku]


def clear(request: Request) -> None:
    request.session["cart"] = []


def count(request: Request) -> int:
    return sum(l["qty"] for l in _raw(request))


def view(request: Request) -> dict:
    """Enriched cart for rendering: resolves products and computes totals."""
    items = []
    subtotal = 0.0
    for line in _raw(request):
        product = catalog.by_sku(line["sku"])
        if product is None:
            continue
        qty = line["qty"]
        line_total = round(product.price * qty, 2)
        subtotal += line_total
        items.append({"product": product, "qty": qty, "line_total": line_total})
    subtotal = round(subtotal, 2)
    return {
        "items": items,
        "subtotal": subtotal,
        "count": sum(i["qty"] for i in items),
        "currency": "USD",
        "empty": not items,
    }


def to_order_payload(request: Request, payment_method_token: str, currency: str = "USD") -> dict:
    """Build a backend PlaceOrderRequest from the current cart."""
    items = []
    for line in _raw(request):
        product = catalog.by_sku(line["sku"])
        if product is None:
            continue
        items.append({
            "sku": product.sku,
            "brand": product.brand,
            "quantity": line["qty"],
            "unitPrice": product.price,
        })
    return {
        "items": items,
        "paymentMethodToken": payment_method_token,
        "currency": currency,
    }
