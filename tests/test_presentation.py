"""Unit tests for presentation helpers (app/presentation.py)."""
from app import presentation as pres


def test_order_status_meta_tones():
    assert pres.order_status_meta("CONFIRMED")["tone"] == "ok"
    assert pres.order_status_meta("FAILED")["tone"] == "bad"
    assert pres.order_status_meta("PAYMENT_PENDING")["tone"] == "warn"
    assert pres.order_status_meta("CREATED")["tone"] == "info"
    # unknown status still returns a usable dict
    meta = pres.order_status_meta("WHATEVER")
    assert "label" in meta and "tone" in meta


def test_payment_status_meta():
    assert pres.payment_status_meta("CAPTURED")["tone"] == "ok"
    assert pres.payment_status_meta("FAILED")["tone"] == "bad"
    assert pres.payment_status_meta("PENDING")["tone"] == "warn"


def test_order_progress_counts_completed_steps():
    assert pres.order_progress("CREATED") == 1
    assert pres.order_progress("INVENTORY_RESERVED") == 2
    assert pres.order_progress("PAYMENT_PENDING") == 3
    assert pres.order_progress("CONFIRMED") == 4
    assert pres.order_progress("COMPENSATING") == 2
    assert pres.order_progress("FAILED") == 0
    assert pres.order_progress("CANCELLED") == 0


def test_is_live_order():
    assert pres.is_live_order("PAYMENT_PENDING") is True
    assert pres.is_live_order("COMPENSATING") is True
    assert pres.is_live_order("CONFIRMED") is False
    assert pres.is_live_order("FAILED") is False


def test_money_formats_with_symbols():
    assert pres.money(1199) == "$1,199.00"
    assert pres.money(1199.5, "EUR") == "€1,199.50"
    assert pres.money(0) == "$0.00"
    # non-numeric input degrades gracefully rather than raising
    assert pres.money(None).startswith("$")


def test_order_flow_sequence():
    assert pres.ORDER_FLOW == ("CREATED", "INVENTORY_RESERVED", "PAYMENT_PENDING", "CONFIRMED")
