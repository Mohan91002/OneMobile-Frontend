"""A local stand-in for the OneMobile backend — OIDC token endpoint + API gateway.

This lets you run the storefront in real **live mode** (talking OAuth2 + HTTP over
the wire) without booting the full Java/Kafka/Keycloak stack. It implements the
exact contracts the storefront's live code path expects:

  * POST /realms/onemobile/protocol/openid-connect/token   (password + refresh grants)
  * POST/GET /api/v1/orders , GET /api/v1/orders/{id}
  * GET /api/v1/payments?orderId=...
  * GET/PUT /api/v1/profiles/me , POST /api/v1/profiles/me/addresses

Order/payment behaviour is delegated to ``app.demo`` so it matches demo mode
(the same Saga simulation), just served over HTTP with real JWTs. It is NOT a
security boundary — tokens are unsigned; use it only for local development/tests.

Run:  uvicorn devtools.mock_backend:app --port 8099
"""
from __future__ import annotations

import base64
import json
import time

from fastapi import FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from app import auth, demo

ISSUER = "http://127.0.0.1:8099/realms/onemobile"

app = FastAPI(title="OneMobile mock backend")


# --------------------------------------------------------------------------- #
# OIDC token endpoint
# --------------------------------------------------------------------------- #
def _b64url(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _mint_jwt(user: dict, ttl: int = 300) -> str:
    header = _b64url({"alg": "none", "typ": "JWT"})
    now = int(time.time())
    payload = _b64url({
        "iss": ISSUER,
        "sub": user["sub"],
        "preferred_username": user["username"],
        "name": user["name"],
        "email": user["email"],
        "realm_access": {"roles": user["roles"]},
        "iat": now,
        "exp": now + ttl,
        "typ": "Bearer",
    })
    return f"{header}.{payload}.sig"


def _token_response(user: dict) -> dict:
    return {
        "access_token": _mint_jwt(user, ttl=300),
        "refresh_token": _mint_jwt(user, ttl=1800),
        "token_type": "Bearer",
        "expires_in": 300,
        "refresh_expires_in": 1800,
        "scope": "openid profile email",
    }


@app.post("/realms/onemobile/protocol/openid-connect/token")
async def token(
    grant_type: str = Form(...),
    username: str | None = Form(None),
    password: str | None = Form(None),
    refresh_token: str | None = Form(None),
    client_id: str | None = Form(None),
):
    if grant_type == "password":
        user = demo.authenticate(username or "", password or "")
        if not user:
            return JSONResponse(
                {"error": "invalid_grant", "error_description": "Invalid user credentials"},
                status_code=401,
            )
        return _token_response(user)

    if grant_type == "refresh_token":
        claims = auth.decode_claims(refresh_token or "")
        uname = claims.get("preferred_username")
        user = demo.authenticate(uname or "", uname or "")  # demo pw == username
        if not user:
            return JSONResponse({"error": "invalid_grant"}, status_code=401)
        return _token_response(user)

    return JSONResponse({"error": "unsupported_grant_type"}, status_code=400)


# --------------------------------------------------------------------------- #
# Gateway — resolve the caller from the Bearer token, then delegate to app.demo
# --------------------------------------------------------------------------- #
def _caller(authorization: str | None) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    claims = auth.decode_claims(authorization.split(" ", 1)[1])
    user = auth.user_from_claims(claims)
    if not user.get("sub"):
        raise HTTPException(status_code=401, detail="Invalid token")
    return user


@app.post("/api/v1/orders", status_code=202)
async def place_order(request: Request, authorization: str | None = Header(None)):
    user = _caller(authorization)
    payload = await request.json()
    return demo.place_order(user, payload)


@app.get("/api/v1/orders")
async def list_orders(authorization: str | None = Header(None)):
    user = _caller(authorization)
    return demo.list_orders(user["sub"])


@app.get("/api/v1/orders/{order_id}")
async def get_order(order_id: str, authorization: str | None = Header(None)):
    user = _caller(authorization)
    order = demo.get_order(order_id, user["sub"])
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@app.get("/api/v1/payments")
async def get_payment(orderId: str, authorization: str | None = Header(None)):
    user = _caller(authorization)
    payment = demo.get_payment_for_order(orderId, user["sub"])
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment


@app.get("/api/v1/profiles/me")
async def get_profile(authorization: str | None = Header(None)):
    return demo.get_profile(_caller(authorization))


@app.put("/api/v1/profiles/me")
async def update_profile(request: Request, authorization: str | None = Header(None)):
    user = _caller(authorization)
    body = await request.json()
    return demo.update_profile(user, body.get("fullName", user["name"]))


@app.post("/api/v1/profiles/me/addresses")
async def add_address(request: Request, authorization: str | None = Header(None)):
    user = _caller(authorization)
    return demo.add_address(user, await request.json())


# --------------------------------------------------------------------------- #
# Health + test hook (fast-forward the Saga clock so tests don't sleep)
# --------------------------------------------------------------------------- #
@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.post("/__test__/advance")
async def advance(request: Request):
    body = await request.json()
    seconds = float(body.get("seconds", 0))
    for record in demo._ORDERS.values():
        record["_created"] -= seconds
    return {"advanced": seconds, "orders": len(demo._ORDERS)}
