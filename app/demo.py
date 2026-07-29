"""In-memory demo backend.

Lets the storefront run end-to-end with **no** Java backend: it authenticates the
seeded `hanuman`/`bob` users and simulates the OneMobile order Saga over ~8 seconds
so the order-status UI shows a realistic CREATED → … → CONFIRMED progression
(or a decline path). Data is process-local and resets on restart.
"""
from __future__ import annotations

import time
import uuid
from threading import RLock

# Stable subject UUIDs so a user's orders survive within a process run.
_DEMO_USERS: dict[str, dict] = {
    "hanuman": {
        "sub": "11111111-1111-1111-1111-111111111111",
        "username": "hanuman",
        "password": "hanuman",
        "name": "Hanuman",
        "email": "hanuman@onemobile.dev",
        "roles": ["CUSTOMER"],
    },
    "bob": {
        "sub": "22222222-2222-2222-2222-222222222222",
        "username": "bob",
        "password": "bob",
        "name": "Bob Rivera",
        "email": "bob@onemobile.dev",
        "roles": ["CUSTOMER", "CSR"],
    },
}

# Saga timeline (seconds since order creation) — tuned for a live-feeling demo.
_T_RESERVED = 2.0
_T_PAYMENT = 4.0
_T_SETTLE = 6.0
_T_FAILED = 8.0

_ORDERS: dict[str, dict] = {}
_PROFILES: dict[str, dict] = {}
_LOCK = RLock()


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
def authenticate(username: str, password: str) -> dict | None:
    user = _DEMO_USERS.get(username.strip().lower())
    if user and password == user["password"]:
        return _public_user(user)
    return None


def demo_credentials() -> list[dict]:
    return [{"username": u["username"], "roles": u["roles"]} for u in _DEMO_USERS.values()]


def _public_user(user: dict) -> dict:
    return {k: user[k] for k in ("sub", "username", "name", "email", "roles")}


# ---------------------------------------------------------------------------
# Orders  (Saga simulation)
# ---------------------------------------------------------------------------
def _should_fail(payment_token: str) -> bool:
    t = (payment_token or "").lower()
    return "fail" in t or "decline" in t


def place_order(user: dict, payload: dict) -> dict:
    lines = [
        {
            "sku": i["sku"],
            "brand": i["brand"],
            "quantity": int(i["quantity"]),
            "unitPrice": float(i["unitPrice"]),
        }
        for i in payload.get("items", [])
    ]
    total = round(sum(l["quantity"] * l["unitPrice"] for l in lines), 2)
    order_id = str(uuid.uuid4())
    record = {
        "orderId": order_id,
        "customerId": user["sub"],
        "currency": payload.get("currency") or "USD",
        "totalAmount": total,
        "lines": lines,
        "_created": time.time(),
        "_fail": _should_fail(payload.get("paymentMethodToken", "")),
        "_paymentId": str(uuid.uuid4()),
        "_psp": f"psp_demo_{uuid.uuid4().hex[:12]}",
    }
    with _LOCK:
        _ORDERS[order_id] = record
    return _project_order(record)


def list_orders(user_sub: str) -> list[dict]:
    with _LOCK:
        mine = [r for r in _ORDERS.values() if r["customerId"] == user_sub]
    mine.sort(key=lambda r: r["_created"], reverse=True)
    return [_project_order(r) for r in mine]


def get_order(order_id: str, user_sub: str) -> dict | None:
    with _LOCK:
        record = _ORDERS.get(order_id)
    if not record or record["customerId"] != user_sub:
        return None
    return _project_order(record)


def get_payment_for_order(order_id: str, user_sub: str) -> dict | None:
    with _LOCK:
        record = _ORDERS.get(order_id)
    if not record or record["customerId"] != user_sub:
        return None
    elapsed = time.time() - record["_created"]
    if elapsed < _T_PAYMENT:
        return None  # payment not initiated yet
    return _project_payment(record, elapsed)


def _order_status(record: dict, elapsed: float) -> tuple[str, str | None]:
    if record["_fail"]:
        if elapsed < _T_RESERVED:
            return "CREATED", None
        if elapsed < _T_PAYMENT:
            return "INVENTORY_RESERVED", None
        if elapsed < _T_SETTLE:
            return "PAYMENT_PENDING", None
        if elapsed < _T_FAILED:
            return "COMPENSATING", None
        return "FAILED", "Card declined by issuer (demo)"
    # happy path
    if elapsed < _T_RESERVED:
        return "CREATED", None
    if elapsed < _T_PAYMENT:
        return "INVENTORY_RESERVED", None
    if elapsed < _T_SETTLE:
        return "PAYMENT_PENDING", None
    return "CONFIRMED", None


def _project_order(record: dict) -> dict:
    elapsed = time.time() - record["_created"]
    status, failure = _order_status(record, elapsed)
    created_iso = _iso(record["_created"])
    return {
        "orderId": record["orderId"],
        "customerId": record["customerId"],
        "status": status,
        "currency": record["currency"],
        "totalAmount": record["totalAmount"],
        "failureReason": failure,
        "lines": record["lines"],
        "createdAt": created_iso,
        "updatedAt": _iso(time.time()),
    }


def _project_payment(record: dict, elapsed: float) -> dict:
    if record["_fail"]:
        status = "FAILED" if elapsed >= _T_FAILED else "PENDING"
        failure = "Card declined by issuer (demo)" if status == "FAILED" else None
    else:
        status = "CAPTURED" if elapsed >= _T_SETTLE else "PENDING"
        failure = None
    return {
        "paymentId": record["_paymentId"],
        "orderId": record["orderId"],
        "customerId": record["customerId"],
        "status": status,
        "amount": record["totalAmount"],
        "currency": record["currency"],
        "pspReference": record["_psp"] if status == "CAPTURED" else None,
        "failureReason": failure,
        "createdAt": _iso(record["_created"] + _T_PAYMENT),
        "updatedAt": _iso(time.time()),
    }


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------
def _ensure_profile(user: dict) -> dict:
    """Return the stored profile, creating it on first access. Caller holds _LOCK."""
    profile = _PROFILES.get(user["sub"])
    if profile is None:
        now = _iso(time.time())
        profile = {
            "id": user["sub"],
            "username": user["username"],
            "email": user["email"],
            "fullName": user["name"],
            "addresses": [],
            "roles": user["roles"],
            "createdAt": now,
            "updatedAt": now,
        }
        _PROFILES[user["sub"]] = profile
    return profile


def get_profile(user: dict) -> dict:
    with _LOCK:
        return dict(_ensure_profile(user))


def update_profile(user: dict, full_name: str) -> dict:
    with _LOCK:
        profile = _ensure_profile(user)
        profile["fullName"] = full_name
        profile["updatedAt"] = _iso(time.time())
        return dict(profile)


def add_address(user: dict, address: dict) -> dict:
    with _LOCK:
        profile = _ensure_profile(user)
        profile["addresses"] = profile.get("addresses", []) + [address]
        profile["updatedAt"] = _iso(time.time())
        return dict(profile)


def _iso(epoch: float) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat(timespec="seconds")
