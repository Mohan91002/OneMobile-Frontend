"""Unit tests for the in-memory demo Saga simulation (app/demo.py).

The Saga advances on wall-clock time; instead of sleeping we back-date the order
record's ``_created`` timestamp to a target elapsed time.
"""
import time

import pytest

from app import demo

SKU = "IPHONE-15-PRO-256-BLK"


def _payload(token: str) -> dict:
    return {
        "items": [{"sku": SKU, "brand": "Apple", "quantity": 1, "unitPrice": 1199.0}],
        "paymentMethodToken": token,
        "currency": "USD",
    }


@pytest.fixture
def user():
    u = demo.authenticate("hanuman", "hanuman")
    assert u is not None
    return u


def _set_elapsed(order_id: str, seconds: float) -> None:
    demo._ORDERS[order_id]["_created"] = time.time() - seconds


def test_authenticate_hanuman_and_reject_bad_password():
    assert demo.authenticate("hanuman", "hanuman") is not None
    assert demo.authenticate("hanuman", "nope") is None
    assert demo.authenticate("nobody", "nobody") is None


def test_happy_path_transitions(user):
    order = demo.place_order(user, _payload("pm_visa_demo"))
    oid = order["orderId"]
    assert order["status"] == "CREATED"
    assert order["totalAmount"] == 1199.0

    _set_elapsed(oid, 3)
    assert demo.get_order(oid, user["sub"])["status"] == "INVENTORY_RESERVED"

    _set_elapsed(oid, 5)
    assert demo.get_order(oid, user["sub"])["status"] == "PAYMENT_PENDING"

    _set_elapsed(oid, 7)
    settled = demo.get_order(oid, user["sub"])
    assert settled["status"] == "CONFIRMED"
    payment = demo.get_payment_for_order(oid, user["sub"])
    assert payment["status"] == "CAPTURED"
    assert payment["pspReference"]


def test_decline_path_compensates_and_fails(user):
    order = demo.place_order(user, _payload("pm_decline_demo"))
    oid = order["orderId"]

    _set_elapsed(oid, 7)  # between settle and failed → compensating
    assert demo.get_order(oid, user["sub"])["status"] == "COMPENSATING"

    _set_elapsed(oid, 9)
    failed = demo.get_order(oid, user["sub"])
    assert failed["status"] == "FAILED"
    assert "declined" in (failed["failureReason"] or "").lower()
    payment = demo.get_payment_for_order(oid, user["sub"])
    assert payment["status"] == "FAILED"


def test_payment_not_initiated_early(user):
    order = demo.place_order(user, _payload("pm_visa_demo"))
    oid = order["orderId"]
    _set_elapsed(oid, 1)  # before T_PAYMENT (4s)
    assert demo.get_payment_for_order(oid, user["sub"]) is None


def test_order_isolated_per_customer(user):
    order = demo.place_order(user, _payload("pm_visa_demo"))
    assert demo.get_order(order["orderId"], "some-other-sub") is None
