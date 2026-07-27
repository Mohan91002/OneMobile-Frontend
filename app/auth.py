"""Keycloak (OIDC) authentication for the BFF.

Uses the Resource Owner Password Credentials grant against the realm's public
`onemobile-web` client (direct-access-grants are enabled in the demo realm).
Tokens live only in the server-side session; the browser never sees a JWT.
"""
from __future__ import annotations

import base64
import binascii
import json
import time
from dataclasses import dataclass

import httpx

from .config import Settings


class AuthError(Exception):
    """Invalid credentials or an OIDC error response (HTTP 4xx from Keycloak)."""


class BackendUnavailable(Exception):
    """Keycloak / gateway could not be reached (connection/timeout)."""


@dataclass
class TokenSet:
    access_token: str
    refresh_token: str | None
    expires_at: float          # epoch seconds
    refresh_expires_at: float

    @classmethod
    def from_response(cls, data: dict) -> "TokenSet":
        now = time.time()
        return cls(
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token"),
            expires_at=now + float(data.get("expires_in", 300)) - 15,  # 15s safety margin
            refresh_expires_at=now + float(data.get("refresh_expires_in", 1800)) - 15,
        )

    @property
    def expired(self) -> bool:
        return time.time() >= self.expires_at

    @property
    def refreshable(self) -> bool:
        return bool(self.refresh_token) and time.time() < self.refresh_expires_at


def _form(settings: Settings) -> dict[str, str]:
    form = {"client_id": settings.oidc_client_id}
    if settings.oidc_client_secret:
        form["client_secret"] = settings.oidc_client_secret
    return form


async def login(settings: Settings, username: str, password: str) -> TokenSet:
    """Exchange username/password for tokens. Raises AuthError / BackendUnavailable."""
    form = _form(settings) | {
        "grant_type": "password",
        "username": username,
        "password": password,
        "scope": "openid profile email",
    }
    return await _token_request(settings, form)


async def refresh(settings: Settings, refresh_token: str) -> TokenSet:
    form = _form(settings) | {"grant_type": "refresh_token", "refresh_token": refresh_token}
    return await _token_request(settings, form)


async def _token_request(settings: Settings, form: dict[str, str]) -> TokenSet:
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout) as client:
            resp = await client.post(settings.token_url, data=form)
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout) as exc:
        raise BackendUnavailable(str(exc)) from exc

    if resp.status_code == 200:
        return TokenSet.from_response(resp.json())
    if resp.status_code in (400, 401):
        detail = _error_description(resp)
        raise AuthError(detail)
    raise BackendUnavailable(f"Keycloak returned HTTP {resp.status_code}")


def _error_description(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        return body.get("error_description") or body.get("error") or "Invalid credentials"
    except ValueError:
        return "Invalid credentials"


# --- JWT claim extraction (display only; signature already trusted from Keycloak) ---
def decode_claims(access_token: str) -> dict:
    try:
        payload_b64 = access_token.split(".")[1]
        padding = "=" * (-len(payload_b64) % 4)
        raw = base64.urlsafe_b64decode(payload_b64 + padding)
        return json.loads(raw)
    except (IndexError, ValueError, binascii.Error):
        return {}


# Only surface the roles the app understands (skip Keycloak's default realm roles).
KNOWN_ROLES = {"CUSTOMER", "CSR", "OPS"}


def user_from_claims(claims: dict) -> dict:
    roles = [r for r in claims.get("realm_access", {}).get("roles", []) if r in KNOWN_ROLES]
    username = claims.get("preferred_username") or claims.get("sub", "user")
    return {
        "sub": claims.get("sub"),
        "username": username,
        "name": claims.get("name") or claims.get("given_name") or username,
        "email": claims.get("email"),
        "roles": roles,
    }
