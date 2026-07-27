"""Typed async client for the OneMobile API gateway (the BFF's server-side calls).

Every call carries the caller's bearer token and targets the Spring Cloud
Gateway (`/api/v1/...`). Connection failures raise ``BackendUnavailable`` so the
service layer can decide whether to fall back to demo data (AUTO mode) or surface
an outage; HTTP error responses raise ``BackendError`` with the status + detail.
"""
from __future__ import annotations

import httpx

from .auth import BackendUnavailable
from .config import Settings


class BackendError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"HTTP {status_code}: {detail}")


class BackendClient:
    def __init__(self, settings: Settings, token: str):
        self._settings = settings
        self._token = token

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._settings.gateway_url,
            timeout=self._settings.http_timeout,
            headers={"Authorization": f"Bearer {self._token}"},
        )

    async def _request(self, method: str, path: str, **kw):
        try:
            async with self._client() as client:
                resp = await client.request(method, path, **kw)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout) as exc:
            raise BackendUnavailable(str(exc)) from exc

        if resp.status_code >= 400:
            raise BackendError(resp.status_code, _detail(resp))
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    # --- Orders ---------------------------------------------------------
    async def place_order(self, payload: dict) -> dict:
        return await self._request("POST", "/api/v1/orders", json=payload)

    async def list_orders(self) -> list[dict]:
        return await self._request("GET", "/api/v1/orders") or []

    async def get_order(self, order_id: str) -> dict:
        return await self._request("GET", f"/api/v1/orders/{order_id}")

    # --- Payments -------------------------------------------------------
    async def get_payment_for_order(self, order_id: str) -> dict | None:
        try:
            return await self._request("GET", "/api/v1/payments", params={"orderId": order_id})
        except BackendError as exc:
            if exc.status_code == 404:
                return None       # payment not created yet — expected early in the saga
            raise

    # --- Profile --------------------------------------------------------
    async def get_profile(self) -> dict:
        return await self._request("GET", "/api/v1/profiles/me")

    async def update_profile(self, full_name: str) -> dict:
        return await self._request("PUT", "/api/v1/profiles/me", json={"fullName": full_name})

    async def add_address(self, address: dict) -> dict:
        return await self._request("POST", "/api/v1/profiles/me/addresses", json=address)


def _detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        if isinstance(body, dict):
            return body.get("message") or body.get("error") or resp.text[:200]
    except ValueError:
        pass
    return resp.text[:200] or f"HTTP {resp.status_code}"
