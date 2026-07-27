"""Cart routes (session-backed). Uses Post/Redirect/Get so it works with or
without JavaScript; the header badge reflects the count on every render."""
from __future__ import annotations

from fastapi import APIRouter, Form
from starlette.requests import Request

from .. import cart as cart_svc
from .. import catalog
from ..web import flash, redirect, render

router = APIRouter(prefix="/cart")


@router.get("")
def view_cart(request: Request):
    return render(request, "cart.html", {"cart": cart_svc.view(request)})


@router.post("/add")
def add(request: Request, sku: str = Form(...), qty: int = Form(1), action: str = Form("add")):
    product = catalog.by_sku(sku)
    if not product:
        flash(request, "That product is no longer available.", "error")
        return redirect("/catalog")
    cart_svc.add(request, sku, qty)
    if action == "buy":
        return redirect("/checkout")
    flash(request, f"Added {product.name} to your bag.", "success")
    return redirect("/cart")


@router.post("/update")
def update(request: Request, sku: str = Form(...), qty: int = Form(...)):
    cart_svc.set_qty(request, sku, qty)
    return redirect("/cart")


@router.post("/remove")
def remove(request: Request, sku: str = Form(...)):
    cart_svc.remove(request, sku)
    flash(request, "Item removed from your bag.", "info")
    return redirect("/cart")


@router.post("/clear")
def clear(request: Request):
    cart_svc.clear(request)
    flash(request, "Your bag is now empty.", "info")
    return redirect("/cart")
