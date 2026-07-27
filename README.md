# OneMobile Storefront — Python full-stack frontend

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-BFF-009688.svg?logo=fastapi&logoColor=white)
![Jinja2](https://img.shields.io/badge/Jinja2-server--rendered-B41717.svg?logo=jinja&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

A production-shaped **customer storefront** for the
[OneMobile](../OneMobile) order-management microservices platform — buy
multi-brand phones, place an order, and watch the **Saga** progress in real time.

Built as a **Backend-for-Frontend (BFF)** in **Python** with **FastAPI + Jinja2 +
server-rendered HTML** (progressively enhanced, no JS build step). The Python
server keeps the OAuth2 tokens in a **server-side token store** and talks to the
OneMobile API gateway on the browser's behalf — only an opaque session id reaches
the browser, so the JWT never leaves the server.

---

## Why a BFF (and why it owns a catalog)

The OneMobile Order API is **catalog-agnostic**: `POST /api/v1/orders` takes
`sku`, `brand`, `quantity` and `unitPrice`. There is no product/catalog service.
So the storefront owns the merchandising data ([`app/catalog.py`](app/catalog.py))
and composes the backend APIs:

```
Browser ──HTML──▶ Storefront (FastAPI BFF) ──Bearer JWT──▶ OneMobile API Gateway
                    │  session cookie                        ├─ user-service
                    │  (holds Keycloak tokens)               ├─ order-service (Saga + Outbox)
                    └─ owns product catalog                  └─ payment-service
```

## Features

- 🛍️ **Storefront** — home, brand-filtered catalog, search, sort, product detail
  (Apple, Samsung, Google, OnePlus, Xiaomi, Nothing, Motorola). Device artwork is
  generated as brand-tinted SVG — no image assets.
- 🔐 **Sign-in** via Keycloak (OAuth2 password grant); tokens live only in a
  server-side store ([`app/tokenstore.py`](app/tokenstore.py)) and are
  auto-refreshed — the signed cookie holds just an opaque id.
- 🌗 **Light / dark mode** — a header toggle that persists the choice and
  otherwise follows the OS (no flash on load).
- 🛒 **Cart & checkout** — session cart, demo payment instruments, places a real
  order through the gateway.
- 📦 **Live order tracking** — the order page polls the Saga and animates
  `CREATED → INVENTORY_RESERVED → PAYMENT_PENDING → CONFIRMED` (or the decline
  path), with payment capture status.
- 👤 **Account** — profile + addresses via the User Service.
- 🧪 **Demo mode** — runs fully standalone with an in-memory backend that
  simulates the Saga, so you can try everything without booting the Java stack.

## Quick start (demo mode — zero backend)

```bash
pip install -r requirements.txt
python run.py
```

Open **http://localhost:8090** and sign in as `alice / alice` or `bob / bob`.
Orders are simulated in memory and settle over ~6 seconds; pick the
*“always declines”* card at checkout to see the failure/compensation path.

### Docker

```bash
docker compose up --build      # http://localhost:8090 (demo mode)
```

## Live mode (against the real OneMobile backend)

1. Boot the backend from the sibling repo:

   ```bash
   cd ../OneMobile && docker compose up -d --build
   ```

2. Run the storefront **on the host** so the Keycloak token issuer matches what
   the gateway validates (`http://localhost:8180/...`):

   ```bash
   cp .env.example .env      # then set ONEMOBILE_MODE=live
   python run.py
   ```

   `auto` mode also works: it prefers the live backend and silently falls back to
   demo if Keycloak is unreachable.

### Local live mode (no Docker)

To exercise the **live** OAuth2 + HTTP code path without the Java stack, run the
bundled stand-in backend (OIDC token endpoint + gateway) in one terminal and the
storefront pointed at it in another:

```bash
# terminal 1 — the stand-in backend on :8099
python -m uvicorn devtools.mock_backend:app --port 8099

# terminal 2 — the storefront in live mode
ONEMOBILE_MODE=live \
ONEMOBILE_GATEWAY_URL=http://127.0.0.1:8099 \
ONEMOBILE_OIDC_ISSUER=http://127.0.0.1:8099/realms/onemobile \
python run.py
```

Sign in as `alice / alice`; the storefront now performs a real password-grant
token exchange and calls the gateway over HTTP. This is the same path
`tests/test_live_integration.py` verifies automatically.

> **Issuer note:** the gateway validates the JWT `iss` claim against
> `http://localhost:8180/realms/onemobile`. Requesting tokens from that same URL
> (host mode) keeps `iss` consistent. If you instead run the storefront *inside*
> the backend's docker network, set `ONEMOBILE_OIDC_ISSUER=http://keycloak:8080/realms/onemobile`
> **and** align the gateway's `OIDC_ISSUER_URI` to match.

## Configuration

All via env / `.env` (see [`.env.example`](.env.example)). Key ones:

| Variable | Default | Purpose |
|---|---|---|
| `ONEMOBILE_MODE` | `demo` | `demo` \| `live` \| `auto` |
| `ONEMOBILE_GATEWAY_URL` | `http://localhost:8080` | OneMobile API gateway |
| `ONEMOBILE_OIDC_ISSUER` | `http://localhost:8180/realms/onemobile` | Keycloak realm |
| `ONEMOBILE_OIDC_CLIENT_ID` | `onemobile-web` | Public OIDC client |
| `ONEMOBILE_SESSION_SECRET` | *(dev default)* | **Change in production** — signs the session cookie |
| `ONEMOBILE_PORT` | `8090` | Listen port |

## Project layout

```
app/
├── main.py            # FastAPI app factory, middleware, error handling
├── config.py          # typed settings (pydantic-settings)
├── catalog.py         # the product catalog (owned by the storefront)
├── auth.py            # Keycloak password-grant + token refresh + JWT claims
├── backend.py         # async httpx client → API gateway (orders/payments/profiles)
├── tokenstore.py      # server-side OAuth2 token store (only an id goes in the cookie)
├── demo.py            # in-memory backend + Saga simulation
├── services.py        # one API for the routers; routes live vs demo per session
├── cart.py            # session-backed cart
├── presentation.py    # money + status-metadata helpers (Jinja globals)
├── web.py             # Jinja env, render() + flash helpers
├── routers/           # storefront, auth, cart, checkout, orders, account
├── templates/         # Jinja2 (base + pages + partials)
└── static/            # css / js / svg
devtools/mock_backend.py   # local stand-in: OIDC + gateway (for live mode w/o Docker)
tests/
├── test_smoke.py          # end-to-end flow (demo mode)
└── test_live_integration.py  # live mode against the stand-in (real OAuth2 + HTTP)
```

## Tests

```bash
python -m pytest
```

## Endpoints consumed on the gateway

| Storefront action | Backend call |
|---|---|
| Sign in | `POST {issuer}/protocol/openid-connect/token` |
| Place order | `POST /api/v1/orders` |
| Order history / detail | `GET /api/v1/orders`, `GET /api/v1/orders/{id}` |
| Payment status | `GET /api/v1/payments?orderId={id}` |
| Profile / addresses | `GET|PUT /api/v1/profiles/me`, `POST /api/v1/profiles/me/addresses` |

## License

MIT — see the OneMobile platform repository.
