"""Live-mode integration tests.

These run the storefront in real ``live`` mode (OAuth2 password grant + HTTP calls
over the wire) against the local stand-in backend in ``devtools/mock_backend.py``.
They exercise the ``auth.py`` / ``backend.py`` code paths that demo mode never touches,
and assert the BFF security property: the signed session cookie contains **no JWT**.
"""
import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
MOCK = "http://127.0.0.1:8099"


@pytest.fixture(scope="module")
def mock_backend():
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "devtools.mock_backend:app",
         "--port", "8099", "--log-level", "warning"],
        cwd=str(ROOT),
    )
    try:
        for _ in range(60):
            try:
                if httpx.get(f"{MOCK}/healthz", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.5)
        else:
            proc.terminate()
            pytest.skip("mock backend did not start")
        yield MOCK
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture()
def live_client(mock_backend):
    prev = {k: os.environ.get(k) for k in
            ("ONEMOBILE_MODE", "ONEMOBILE_GATEWAY_URL", "ONEMOBILE_OIDC_ISSUER")}
    os.environ["ONEMOBILE_MODE"] = "live"
    os.environ["ONEMOBILE_GATEWAY_URL"] = MOCK
    os.environ["ONEMOBILE_OIDC_ISSUER"] = f"{MOCK}/realms/onemobile"

    from app.config import get_settings
    get_settings.cache_clear()
    from app.main import create_app

    client = TestClient(create_app())
    settings = get_settings()
    assert settings.mode == "live"
    yield client

    # restore demo defaults so the rest of the suite is unaffected
    for k, v in prev.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    get_settings.cache_clear()


def _decode_session_cookie(client) -> str:
    """Return the decoded (base64) session payload as text — what a browser could read."""
    raw = client.cookies.get("session")
    if not raw:
        return ""
    b64 = raw.split(".")[0]
    b64 += "=" * (-len(b64) % 4)
    try:
        return base64.b64decode(b64).decode("utf-8", "replace")
    except Exception:
        return raw


def test_live_login_keeps_jwt_server_side(live_client):
    r = live_client.post("/login", data={"username": "hanuman", "password": "hanuman"},
                         follow_redirects=False)
    assert r.status_code == 303

    cookie = _decode_session_cookie(live_client)
    # Session references a server-side token id, but carries no JWT / access token.
    assert "tid" in cookie
    assert "access_token" not in cookie
    assert ".sig" not in cookie          # our mock JWTs end in ".sig"
    assert "realm_access" not in cookie  # a JWT claim — must not leak into the cookie

    # A real profile round-trips through the gateway.
    assert "hanuman" in live_client.get("/account").text


def test_live_bad_login(live_client):
    r = live_client.post("/login", data={"username": "hanuman", "password": "wrong"})
    assert r.status_code == 401


def test_live_place_order_and_settle(live_client):
    live_client.post("/login", data={"username": "bob", "password": "bob"}, follow_redirects=False)
    live_client.post("/cart/add", data={"sku": "IPHONE-15-PRO-256-BLK", "qty": 1})
    r = live_client.post("/checkout", data={"payment_method_token": "pm_visa_demo"},
                        follow_redirects=False)
    assert r.status_code == 303
    import re
    oid = re.search(r"/orders/([0-9a-f-]+)", r.headers["location"]).group(1)

    # Freshly placed → still moving.
    s = live_client.get(f"/orders/{oid}/status").text
    assert 'data-live="true"' in s

    # Fast-forward the Saga clock on the backend, then confirm settlement over HTTP.
    httpx.post(f"{MOCK}/__test__/advance", json={"seconds": 7}, timeout=5)
    s = live_client.get(f"/orders/{oid}/status").text
    assert "CONFIRMED" in s and "CAPTURED" in s and 'data-live="false"' in s
