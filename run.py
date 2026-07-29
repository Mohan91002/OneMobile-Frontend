"""Dev entry point: `python run.py` boots the storefront with autoreload."""
from __future__ import annotations

import uvicorn

from app.config import get_settings


def main() -> None:
    settings = get_settings()
    banner = {
        "demo": "DEMO mode — in-memory data, sign in as hanuman/hanuman or bob/bob.",
        "live": f"LIVE mode — gateway {settings.gateway_url}",
        "auto": f"AUTO mode — gateway {settings.gateway_url} (falls back to demo if unreachable)",
    }[settings.mode]
    print(f"\n  {settings.app_name} Storefront")
    print(f"  {banner}")
    print(f"  http://localhost:{settings.port}\n")

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )


if __name__ == "__main__":
    main()
