"""Server-side token store for the BFF.

Starlette's SessionMiddleware *signs* the session cookie but does **not** encrypt
it — its contents are base64-readable in the browser. So the OAuth2 access/refresh
tokens must not live in the cookie. Instead we keep them here, server-side, and put
only an opaque id (`tid`) in the session. The browser therefore never receives a JWT.

This reference implementation is in-memory (process-local): simple and correct for a
single instance. For multi-instance/production, back it with Redis (same interface).
"""
from __future__ import annotations

import secrets
import threading

_STORE: dict[str, dict] = {}
_LOCK = threading.Lock()


def save(data: dict, tid: str | None = None) -> str:
    """Store a token bundle, returning its id. Pass an existing id to overwrite (refresh)."""
    with _LOCK:
        tid = tid or secrets.token_urlsafe(24)
        _STORE[tid] = data
        return tid


def get(tid: str) -> dict | None:
    with _LOCK:
        return _STORE.get(tid)


def delete(tid: str) -> None:
    with _LOCK:
        _STORE.pop(tid, None)
