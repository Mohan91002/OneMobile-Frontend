"""Smoke tests for the OneMobile storefront (demo mode).

Run with:  python -m pytest
These exercise the full browse → login → cart → checkout → order-tracking flow
against the in-memory demo backend, plus the account endpoints. The Saga timeline
is fast-forwarded by back-dating the demo record rather than sleeping.
"""
import re

import pytest
from starlette.testclient import TestClient

from app import demo
from app.main import app

SKU = "IPHONE-15-PRO-256-BLK"


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def auth_client():
    c = TestClient(app)
    r = c.post("/login", data={"username": "hanuman", "password": "hanuman"}, follow_redirects=False)
    assert r.status_code == 303
    return c


# --- Public browsing --------------------------------------------------------
@pytest.mark.parametrize("path", ["/", "/catalog", f"/product/{SKU}", "/cart", "/login", "/healthz"])
def test_public_pages_ok(client, path):
    assert client.get(path).status_code == 200


def test_catalog_filters(client):
    assert client.get("/catalog?brand=Apple&sort=price-asc&q=iphone").status_code == 200


def test_unknown_product_404(client):
    assert client.get("/product/DOES-NOT-EXIST").status_code == 404


# --- Auth -------------------------------------------------------------------
def test_protected_route_redirects_to_login(client):
    r = client.get("/orders", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/login?next=/orders"


def test_bad_login(client):
    r = client.post("/login", data={"username": "hanuman", "password": "nope"})
    assert r.status_code == 401
    assert "Invalid" in r.text


# --- Cart -------------------------------------------------------------------
def test_cart_add_and_view(auth_client):
    auth_client.post("/cart/add", data={"sku": SKU, "qty": 2})
    body = auth_client.get("/cart").text
    assert "iPhone 15 Pro" in body


# --- Checkout + Saga --------------------------------------------------------
def _place(client, token):
    client.post("/cart/add", data={"sku": SKU, "qty": 1})
    r = client.post("/checkout", data={"payment_method_token": token}, follow_redirects=False)
    assert r.status_code == 303
    return re.search(r"/orders/([0-9a-f-]+)", r.headers["location"]).group(1)


def test_checkout_happy_path(auth_client):
    oid = _place(auth_client, "pm_visa_demo")
    # freshly placed -> still live
    s = auth_client.get(f"/orders/{oid}/status").text
    assert 'data-live="true"' in s
    # fast-forward past settlement
    demo._ORDERS[oid]["_created"] -= 7
    s = auth_client.get(f"/orders/{oid}/status").text
    assert "CONFIRMED" in s and "CAPTURED" in s and 'data-live="false"' in s


def test_checkout_decline_path(auth_client):
    oid = _place(auth_client, "pm_decline_demo")
    demo._ORDERS[oid]["_created"] -= 9
    s = auth_client.get(f"/orders/{oid}/status").text
    assert "FAILED" in s and "declined" in s.lower()


def test_order_detail_and_list(auth_client):
    oid = _place(auth_client, "pm_visa_demo")
    assert auth_client.get("/orders").status_code == 200
    assert auth_client.get(f"/orders/{oid}").status_code == 200


# --- Account ----------------------------------------------------------------
def test_profile_and_address(auth_client):
    assert auth_client.get("/account").status_code == 200
    assert auth_client.post("/account/profile", data={"full_name": "Hanuman A."},
                            follow_redirects=False).status_code == 303
    auth_client.post("/account/address", data={
        "line1": "1 Market St", "city": "SF", "postal_code": "94105", "country": "USA",
    }, follow_redirects=False)
    assert "Market St" in auth_client.get("/account").text
