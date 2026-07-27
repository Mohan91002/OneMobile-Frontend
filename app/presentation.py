"""Presentation helpers shared by templates (money formatting, status metadata).

Registered as Jinja globals/filters in ``app.main`` so templates can render the
backend's raw status strings (``CONFIRMED``, ``PAYMENT_PENDING`` …) as friendly,
colour-coded UI without embedding business logic in the markup.
"""
from __future__ import annotations

# Canonical happy-path order lifecycle (mirrors the backend Saga).
ORDER_FLOW: tuple[str, ...] = (
    "CREATED",
    "INVENTORY_RESERVED",
    "PAYMENT_PENDING",
    "CONFIRMED",
)

# tone drives colour: ok (green) / warn (amber) / bad (red) / info (blue)
_ORDER_META: dict[str, dict[str, str]] = {
    "CREATED":            {"label": "Order created", "tone": "info", "icon": "receipt"},
    "INVENTORY_RESERVED": {"label": "Inventory reserved", "tone": "info", "icon": "box"},
    "PAYMENT_PENDING":    {"label": "Payment processing", "tone": "warn", "icon": "clock"},
    "CONFIRMED":          {"label": "Confirmed", "tone": "ok", "icon": "check"},
    "COMPENSATING":       {"label": "Rolling back", "tone": "warn", "icon": "undo"},
    "CANCELLED":          {"label": "Cancelled", "tone": "bad", "icon": "x"},
    "FAILED":             {"label": "Failed", "tone": "bad", "icon": "x"},
}

_PAYMENT_META: dict[str, dict[str, str]] = {
    "PENDING":  {"label": "Pending", "tone": "warn"},
    "CAPTURED": {"label": "Captured", "tone": "ok"},
    "FAILED":   {"label": "Failed", "tone": "bad"},
}

# Order statuses that are still moving — the UI keeps polling while in these.
LIVE_ORDER_STATES = {"CREATED", "INVENTORY_RESERVED", "PAYMENT_PENDING", "COMPENSATING"}


def order_status_meta(status: str) -> dict[str, str]:
    return _ORDER_META.get(status, {"label": status.title(), "tone": "info", "icon": "receipt"})


def payment_status_meta(status: str) -> dict[str, str]:
    return _PAYMENT_META.get(status, {"label": status.title(), "tone": "info"})


def order_progress(status: str) -> int:
    """Return completed-step count (0..len(ORDER_FLOW)) for the progress bar."""
    if status in ("FAILED", "CANCELLED"):
        return 0
    if status == "COMPENSATING":
        return 2
    if status in ORDER_FLOW:
        return ORDER_FLOW.index(status) + 1
    return 0


def is_live_order(status: str) -> bool:
    return status in LIVE_ORDER_STATES


def money(value, currency: str = "USD") -> str:
    symbol = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹"}.get(currency, "")
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return f"{symbol}{value}"
    return f"{symbol}{amount:,.2f}"
