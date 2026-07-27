"""Storefront browsing: home, catalog listing and product detail."""
from __future__ import annotations

from fastapi import APIRouter
from starlette.exceptions import HTTPException
from starlette.requests import Request

from .. import catalog
from ..web import render

router = APIRouter()


@router.get("/")
def home(request: Request):
    return render(request, "home.html", {
        "featured": catalog.featured(4),
        "newest": [p for p in catalog.all_products() if p.badge == "New"][:3],
        "brand_list": catalog.brands(),
    })


@router.get("/catalog")
def catalog_page(
    request: Request,
    brand: str | None = None,
    q: str | None = None,
    sort: str = "featured",
    max_price: float | None = None,
):
    products = catalog.query(brand=brand, q=q, sort=sort, max_price=max_price)
    low, high = catalog.price_bounds()
    return render(request, "catalog.html", {
        "products": products,
        "brand_list": catalog.brands(),
        "active_brand": brand,
        "q": q or "",
        "sort": sort,
        "max_price": max_price,
        "price_low": low,
        "price_high": high,
        "result_count": len(products),
    })


@router.get("/product/{sku}")
def product_page(request: Request, sku: str):
    product = catalog.by_sku(sku)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    related = [
        p for p in catalog.all_products()
        if p.brand == product.brand and p.sku != product.sku
    ][:3]
    if len(related) < 3:
        related += [p for p in catalog.featured(6) if p.sku != product.sku and p not in related]
    return render(request, "product.html", {
        "product": product,
        "related": related[:3],
    })
