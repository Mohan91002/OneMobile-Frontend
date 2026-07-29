"""Unit tests for the session-backed cart (app/cart.py)."""
import pytest

from app import cart, catalog

SKU = "IPHONE-15-PRO-256-BLK"
SKU2 = "PIXEL-8-PRO-256-BAY"


class FakeRequest:
    """Minimal stand-in for a Starlette request — cart only touches `.session`."""

    def __init__(self):
        self.session: dict = {}


@pytest.fixture
def req():
    return FakeRequest()


def test_add_known_and_unknown(req):
    assert cart.add(req, SKU) is True
    assert cart.add(req, "NOPE") is False
    assert cart.count(req) == 1


def test_add_same_sku_accumulates_up_to_max(req):
    for _ in range(cart.MAX_QTY + 5):
        cart.add(req, SKU, 1)
    assert cart.count(req) == cart.MAX_QTY


def test_set_qty_zero_removes(req):
    cart.add(req, SKU, 3)
    cart.set_qty(req, SKU, 0)
    assert cart.count(req) == 0
    assert cart.view(req)["empty"] is True


def test_remove_and_clear(req):
    cart.add(req, SKU)
    cart.add(req, SKU2)
    cart.remove(req, SKU)
    assert cart.count(req) == 1
    cart.clear(req)
    assert cart.count(req) == 0


def test_view_totals_match_catalog_price(req):
    cart.add(req, SKU, 2)
    view = cart.view(req)
    price = catalog.by_sku(SKU).price
    assert view["count"] == 2
    assert view["subtotal"] == round(price * 2, 2)
    assert view["items"][0]["product"].sku == SKU


def test_to_order_payload_shape(req):
    cart.add(req, SKU, 2)
    payload = cart.to_order_payload(req, "pm_visa_demo", "USD")
    assert payload["paymentMethodToken"] == "pm_visa_demo"
    assert payload["currency"] == "USD"
    line = payload["items"][0]
    assert line["sku"] == SKU and line["quantity"] == 2
    assert line["unitPrice"] == catalog.by_sku(SKU).price
