"""Service layer: one API the routers call, backed by either the live OneMobile
gateway or the in-memory demo store.

The live-vs-demo decision is made **once, at login**, and pinned on the session
(`session['demo']`). In AUTO mode a login attempt prefers the real backend and
transparently falls back to demo if Keycloak is unreachable, so the storefront is
always usable. Access tokens are refreshed lazily before each live call.
"""
from __future__ import annotations

from dataclasses import asdict

from starlette.requests import Request

from . import auth, demo, tokenstore
from .auth import AuthError, BackendUnavailable, TokenSet
from .backend import BackendClient, BackendError
from .config import Settings


class NeedsLogin(Exception):
    """Session is missing/expired and cannot be refreshed — send the user to /login."""


class ServiceUnavailable(Exception):
    """A live backend call failed (gateway/Keycloak down) for a live session."""


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------
def current_user(request: Request) -> dict | None:
    return request.session.get("user")


def is_demo_session(request: Request) -> bool:
    return bool(request.session.get("demo"))


def logout(request: Request) -> None:
    tid = request.session.get("tid")
    if tid:
        tokenstore.delete(tid)
    for key in ("user", "tid", "demo"):
        request.session.pop(key, None)


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
async def do_login(settings: Settings, request: Request, username: str, password: str) -> str | None:
    """Authenticate and populate the session. Returns None on success, else an error message."""
    if settings.is_demo:
        return _demo_login(request, username, password)

    # live / auto
    try:
        tokens = await auth.login(settings, username, password)
    except AuthError as exc:
        return str(exc) or "Invalid username or password."
    except BackendUnavailable:
        if settings.allow_demo_fallback:
            return _demo_login(request, username, password, note="(backend offline — demo mode)")
        return "The sign-in service is currently unavailable. Please try again shortly."

    claims = auth.decode_claims(tokens.access_token)
    user = auth.user_from_claims(claims)
    request.session["user"] = user
    request.session["tid"] = tokenstore.save(asdict(tokens))  # tokens stay server-side
    request.session["demo"] = False
    return None


def _demo_login(request: Request, username: str, password: str, note: str = "") -> str | None:
    user = demo.authenticate(username, password)
    if not user:
        return f"Invalid username or password. {note}".strip()
    request.session["user"] = user
    request.session["demo"] = True
    request.session.pop("tid", None)
    return None


# ---------------------------------------------------------------------------
# Live client plumbing (token refresh)
# ---------------------------------------------------------------------------
async def _client(settings: Settings, request: Request) -> BackendClient:
    tid = request.session.get("tid")
    raw = tokenstore.get(tid) if tid else None
    if not raw:
        raise NeedsLogin()
    tokens = TokenSet(**raw)
    if tokens.expired:
        if not tokens.refreshable:
            raise NeedsLogin()
        try:
            tokens = await auth.refresh(settings, tokens.refresh_token)
        except (AuthError, BackendUnavailable) as exc:
            raise NeedsLogin() from exc
        tokenstore.save(asdict(tokens), tid)  # overwrite in place
    return BackendClient(settings, tokens.access_token)


async def _live(settings: Settings, request: Request, call):
    client = await _client(settings, request)
    try:
        return await call(client)
    except BackendUnavailable as exc:
        raise ServiceUnavailable(str(exc)) from exc


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
async def place_order(settings: Settings, request: Request, payload: dict) -> dict:
    user = _require(request)
    if is_demo_session(request):
        return demo.place_order(user, payload)
    return await _live(settings, request, lambda c: c.place_order(payload))


async def list_orders(settings: Settings, request: Request) -> list[dict]:
    user = _require(request)
    if is_demo_session(request):
        return demo.list_orders(user["sub"])
    return await _live(settings, request, lambda c: c.list_orders())


async def get_order(settings: Settings, request: Request, order_id: str) -> dict | None:
    user = _require(request)
    if is_demo_session(request):
        return demo.get_order(order_id, user["sub"])
    try:
        return await _live(settings, request, lambda c: c.get_order(order_id))
    except BackendError as exc:
        if exc.status_code in (403, 404):
            return None
        raise


async def get_payment_for_order(settings: Settings, request: Request, order_id: str) -> dict | None:
    user = _require(request)
    if is_demo_session(request):
        return demo.get_payment_for_order(order_id, user["sub"])
    try:
        return await _live(settings, request, lambda c: c.get_payment_for_order(order_id))
    except BackendError as exc:
        if exc.status_code in (403, 404):
            return None
        raise


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------
async def get_profile(settings: Settings, request: Request) -> dict:
    user = _require(request)
    if is_demo_session(request):
        return demo.get_profile(user)
    return await _live(settings, request, lambda c: c.get_profile())


async def update_profile(settings: Settings, request: Request, full_name: str) -> dict:
    user = _require(request)
    if is_demo_session(request):
        return demo.update_profile(user, full_name)
    return await _live(settings, request, lambda c: c.update_profile(full_name))


async def add_address(settings: Settings, request: Request, address: dict) -> dict:
    user = _require(request)
    if is_demo_session(request):
        return demo.add_address(user, address)
    return await _live(settings, request, lambda c: c.add_address(address))


def _require(request: Request) -> dict:
    user = current_user(request)
    if not user:
        raise NeedsLogin()
    return user
