"""FastAPI application factory: middleware, static assets, error handling and
router wiring for the OneMobile storefront BFF.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING
from urllib.parse import quote

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request
from starlette.responses import RedirectResponse

from . import __version__
from .backend import BackendError
from .config import Settings, get_settings
from .services import NeedsLogin, ServiceUnavailable
from .web import BASE_DIR, render
from .routers import account, auth, cart, checkout, orders, storefront

if TYPE_CHECKING:  # pragma: no cover - typing only
    from codecarbon import EmissionsTracker

logger = logging.getLogger("onemobile")


def _start_emissions_tracker(settings: Settings) -> "EmissionsTracker | None":
    """Start a CodeCarbon tracker when ``ONEMOBILE_TRACK_EMISSIONS`` is set.

    Returns the running tracker (so it can be stopped on shutdown), or ``None``
    when tracking is disabled or the optional ``codecarbon`` dependency is not
    installed — the app must run fine either way.
    """
    if not settings.track_emissions:
        return None
    try:
        from codecarbon import EmissionsTracker
    except ImportError:
        logger.warning(
            "ONEMOBILE_TRACK_EMISSIONS is set but 'codecarbon' is not installed; "
            "run `pip install codecarbon` to record this run's energy / CO2."
        )
        return None

    tracker = EmissionsTracker(
        project_name=settings.emissions_project_name,
        output_dir=settings.emissions_output_dir,
        output_file=settings.emissions_output_file,
        save_to_file=True,
        log_level="warning",
    )
    tracker.start()
    logger.info(
        "CodeCarbon emissions tracking started (→ %s/%s)",
        settings.emissions_output_dir,
        settings.emissions_output_file,
    )
    return tracker


def _stop_emissions_tracker(tracker: "EmissionsTracker | None") -> None:
    """Stop the tracker (if any) and log the run's footprint. Never raises."""
    if tracker is None:
        return
    try:
        emissions_kg = tracker.stop()
    except Exception:  # pragma: no cover - defensive; shutdown must not fail
        logger.exception("Failed to stop the CodeCarbon emissions tracker")
        return
    if emissions_kg is not None:
        logger.info("CodeCarbon: %.6g kg CO2eq recorded for this run", emissions_kg)


def create_app() -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        tracker = _start_emissions_tracker(settings)
        try:
            yield
        finally:
            _stop_emissions_tracker(tracker)

    app = FastAPI(
        title=f"{settings.app_name} Storefront",
        version=__version__,
        lifespan=lifespan,
    )

    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret,
        same_site="lax",
        https_only=False,          # set True behind TLS in production
        max_age=60 * 60 * 8,       # 8h
    )

    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

    # --- Routers ---
    app.include_router(storefront.router)
    app.include_router(auth.router)
    app.include_router(cart.router)
    app.include_router(checkout.router)
    app.include_router(orders.router)
    app.include_router(account.router)

    # --- Health / meta ---
    @app.get("/healthz", include_in_schema=False)
    def healthz():
        return {"status": "ok", "mode": settings.mode, "version": __version__}

    # --- Error handling ---
    @app.exception_handler(NeedsLogin)
    async def _needs_login(request: Request, exc: NeedsLogin):
        nxt = quote(request.url.path)
        return RedirectResponse(f"/login?next={nxt}", status_code=303)

    @app.exception_handler(ServiceUnavailable)
    async def _unavailable(request: Request, exc: ServiceUnavailable):
        return render(request, "error.html", {
            "code": 503,
            "title": "Backend unavailable",
            "message": "We couldn't reach the OneMobile services. Please try again in a moment.",
        }, status_code=503)

    @app.exception_handler(BackendError)
    async def _backend_error(request: Request, exc: BackendError):
        return render(request, "error.html", {
            "code": exc.status_code,
            "title": "Something went wrong",
            "message": exc.detail,
        }, status_code=exc.status_code if 400 <= exc.status_code < 600 else 500)

    @app.exception_handler(StarletteHTTPException)
    async def _http_exc(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return render(request, "error.html", {
                "code": 404,
                "title": "Page not found",
                "message": "The page or product you're looking for doesn't exist.",
            }, status_code=404)
        return render(request, "error.html", {
            "code": exc.status_code,
            "title": "Error",
            "message": exc.detail or "Unexpected error.",
        }, status_code=exc.status_code)

    return app


app = create_app()
