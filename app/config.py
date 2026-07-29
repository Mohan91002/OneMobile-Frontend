"""Typed application configuration, loaded from environment / `.env`.

Every setting has a demo-friendly default so the storefront runs with zero
configuration (`python run.py`) and flips to the real OneMobile backend by
setting `ONEMOBILE_MODE=live` (or `auto`) in a `.env` file.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

Mode = Literal["demo", "live", "auto"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ONEMOBILE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    app_name: str = "OneMobile"
    host: str = "0.0.0.0"
    port: int = 8090
    session_secret: str = "dev-only-insecure-secret-change-me"

    # --- Mode ---
    mode: Mode = "demo"

    # --- Backend (live/auto) ---
    gateway_url: str = "http://localhost:8080"
    oidc_issuer: str = "http://localhost:8180/realms/onemobile"
    oidc_client_id: str = "onemobile-web"
    oidc_client_secret: str = ""
    http_timeout: float = 8.0

    # --- Emissions tracking (CodeCarbon; opt-in, off by default) ---
    track_emissions: bool = False
    emissions_project_name: str = "onemobile-storefront"
    emissions_output_dir: str = "."
    emissions_output_file: str = "emissions.csv"

    # --- Derived helpers ---
    @property
    def token_url(self) -> str:
        return f"{self.oidc_issuer.rstrip('/')}/protocol/openid-connect/token"

    @property
    def is_demo(self) -> bool:
        """True when the app should serve in-memory data rather than call the backend.

        In `auto` mode this starts False (prefer live) and the request layer may
        flip a request into demo behaviour if the backend is unreachable.
        """
        return self.mode == "demo"

    @property
    def allow_live(self) -> bool:
        return self.mode in ("live", "auto")

    @property
    def allow_demo_fallback(self) -> bool:
        return self.mode in ("demo", "auto")


@lru_cache
def get_settings() -> Settings:
    return Settings()
