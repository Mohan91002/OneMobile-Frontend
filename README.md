# OneMobile Storefront — Python full-stack frontend

![Python](https://img.shields.io/badge/Python-3.14-3776AB.svg?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-BFF-009688.svg?logo=fastapi&logoColor=white)
![Jinja2](https://img.shields.io/badge/Jinja2-server--rendered-B41717.svg?logo=jinja&logoColor=white)
![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC.svg?logo=pytest&logoColor=white)
![CodeCarbon](https://img.shields.io/badge/CodeCarbon-emissions--aware-4CAF50.svg?logo=leaflet&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

A production-shaped **customer storefront** for the OneMobile order-management microservices
platform — browse multi-brand phones, place an order, and **watch the order Saga progress in
real time**.

It's built as a **Backend-for-Frontend (BFF)** in **Python** with **FastAPI + Jinja2 +
server-rendered HTML** (progressively enhanced — no JS build step, no image assets). The Python
server keeps the OAuth2 tokens in a **server-side token store** and talks to the OneMobile API
gateway on the browser's behalf, so **the JWT never leaves the server** — only an opaque session
id reaches the browser.

> New here? Start with **[Quick start](#quick-start-demo-mode--zero-backend)**, then skim the
> **[architecture overview](docs/ARCHITECTURE.md)** for the full picture and diagrams.

---

## Contents

- [What this is](#what-this-is) · [Why a BFF](#why-a-bff-and-why-it-owns-a-catalog)
- [Architecture at a glance](#architecture-at-a-glance)
- [Features](#features) · [Quick start](#quick-start-demo-mode--zero-backend)
- [Live mode](#live-mode-against-the-real-onemobile-backend) · [Configuration](#configuration)
- [Project layout & module guide](#project-layout--module-guide)
- [Testing](#testing) · [Sustainability](#sustainability--emissions-tracking) · [Endpoints consumed](#endpoints-consumed-on-the-gateway)

## What this is

The OneMobile backend is a set of Java microservices (order, payment, user) fronted by an API
gateway, with a Keycloak identity provider and a Kafka-driven order **Saga**. This repository is
**only the customer-facing storefront** for that platform. It can run two ways:

- **Demo mode (default)** — completely standalone. Orders, payments and the Saga are simulated
  in memory, so you can click through the entire experience with **no backend at all**.
- **Live mode** — signs in against Keycloak and calls the real API gateway over HTTP.

## Why a BFF (and why it owns a catalog)

The OneMobile Order API is **catalog-agnostic**: `POST /api/v1/orders` takes `sku`, `brand`,
`quantity` and `unitPrice`. There is no product/catalog service — so the storefront **owns the
merchandising data** ([`app/catalog.py`](app/catalog.py)) and composes the backend order/payment/
profile APIs behind one browser-friendly surface. The BFF also owns the session and the OAuth
tokens, which is what keeps the JWT off the browser (see [Security](docs/ARCHITECTURE.md#8-security-model)).

## Architecture at a glance

```
Browser ──HTML──▶ Storefront (FastAPI BFF) ──Bearer JWT──▶ OneMobile API Gateway
                    │  opaque session cookie                 ├─ user-service
                    │  (Keycloak tokens held server-side)    ├─ order-service (Saga + Outbox)
                    └─ owns the product catalog + demo Saga   └─ payment-service
```

Full container/sequence/flow diagrams live in **[`docs/`](docs/ARCHITECTURE.md)**.

## Features

- 🛍️ **Storefront** — home, brand-filtered catalog, search, sort, product detail
  (Apple, Samsung, Google, OnePlus, Xiaomi, Nothing, Motorola). Device artwork is generated as
  brand-tinted **SVG** — no image assets.
- 🔐 **Sign-in** via Keycloak (OAuth2 password grant); tokens live only in a server-side store
  ([`app/tokenstore.py`](app/tokenstore.py)) and are auto-refreshed — the signed cookie holds
  just an opaque id.
- 🌗 **Light / dark mode** — a header toggle that persists and otherwise follows the OS
  (no flash on load).
- 🛒 **Cart & checkout** — session cart, demo payment instruments, places a real order.
- 📦 **Live order tracking** — the order page polls the Saga and animates
  `CREATED → INVENTORY_RESERVED → PAYMENT_PENDING → CONFIRMED` (or the decline/compensation path),
  with payment-capture status.
- 👤 **Account** — profile + addresses via the User Service.
- 🧪 **Demo mode** — runs fully standalone with an in-memory backend that simulates the Saga.

## Quick start (demo mode — zero backend)

```bash
pip install -r requirements.txt
python run.py
```

Open **http://localhost:8090** and sign in as `hanuman / hanuman` or `bob / bob`.
Orders are simulated in memory and settle over ~6 seconds; pick the *"always declines"* card at
checkout to see the failure/compensation path.

### Docker

```bash
docker compose up --build      # http://localhost:8090 (demo mode)
```

## Live mode (against the real OneMobile backend)

Point the storefront at a running gateway + Keycloak and set `ONEMOBILE_MODE=live` (or `auto`,
which prefers live and silently falls back to demo if Keycloak is unreachable):

```bash
cp .env.example .env      # then set ONEMOBILE_MODE=live
python run.py
```

### Local live mode (no Docker, no Java stack)

To exercise the **live** OAuth2 + HTTP code path without any backend, run the bundled stand-in
(OIDC token endpoint + gateway) in one terminal and the storefront pointed at it in another:

```bash
# terminal 1 — the stand-in backend on :8099
python -m uvicorn devtools.mock_backend:app --port 8099

# terminal 2 — the storefront in live mode
ONEMOBILE_MODE=live \
ONEMOBILE_GATEWAY_URL=http://127.0.0.1:8099 \
ONEMOBILE_OIDC_ISSUER=http://127.0.0.1:8099/realms/onemobile \
python run.py
```

Sign in as `hanuman / hanuman`; the storefront now performs a real password-grant token exchange
and calls the gateway over HTTP. This is the same path
[`tests/test_live_integration.py`](tests/test_live_integration.py) verifies automatically.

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
| `ONEMOBILE_TRACK_EMISSIONS` | `0` | `1`/`true` measures energy + CO₂ with CodeCarbon (see [Sustainability](#sustainability--emissions-tracking)) |

## Project layout & module guide

```
app/
├── main.py            # FastAPI app factory: middleware, static, routers, error handling
├── config.py          # typed settings (pydantic-settings); demo/live/auto mode
├── catalog.py         # the product catalog (owned by the storefront) + query helpers
├── auth.py            # Keycloak password-grant + token refresh + JWT claim extraction
├── backend.py         # async httpx client → API gateway (orders/payments/profiles)
├── tokenstore.py      # server-side OAuth2 token store (only an id goes in the cookie)
├── demo.py            # in-memory backend + Saga simulation (settles over ~6–8s)
├── services.py        # one API for the routers; routes live vs demo per session
├── cart.py            # session-backed cart (re-resolves prices from the catalog)
├── presentation.py    # money + status-metadata helpers (Jinja globals)
├── web.py             # Jinja env, render() + flash helpers
├── routers/           # storefront, auth, cart, checkout, orders, account
├── templates/         # Jinja2 (base + pages + partials, incl. the live order_status card)
└── static/            # css / progressive-enhancement js / favicon
devtools/mock_backend.py   # local stand-in: OIDC + gateway (for live mode without Docker)
docs/                      # architecture overview + rendered Mermaid diagrams
tests/                     # pytest: unit + smoke (demo) + live integration
run.py                     # dev entry point (uvicorn + autoreload)
```

Each module's role is described in detail in
**[`docs/ARCHITECTURE.md` §4 (module map)](docs/ARCHITECTURE.md#4-module-map)**.

## Testing

```bash
python -m pytest
```

| Test file | Covers |
|---|---|
| [`tests/test_catalog.py`](tests/test_catalog.py) | catalog lookup, filter/search/sort, featured, price bounds |
| [`tests/test_cart.py`](tests/test_cart.py) | add/update/remove/clear, max quantity, totals, order payload |
| [`tests/test_demo_saga.py`](tests/test_demo_saga.py) | Saga status transitions over time (happy + decline), payment projection |
| [`tests/test_presentation.py`](tests/test_presentation.py) | status metadata, progress, `is_live_order`, money formatting |
| [`tests/test_smoke.py`](tests/test_smoke.py) | end-to-end demo flow: browse → login → cart → checkout → tracking → account |
| [`tests/test_live_integration.py`](tests/test_live_integration.py) | real OAuth2 + HTTP vs. the mock backend; asserts the JWT stays server-side |

## Sustainability — emissions tracking

The storefront can measure its own **energy use and carbon footprint** with
[CodeCarbon](https://codecarbon.io). It's **opt-in** and off by default, so a normal run has
zero overhead. Enable it with one environment variable:

```bash
pip install -r requirements.txt         # includes codecarbon
ONEMOBILE_TRACK_EMISSIONS=1 python run.py
```

A CodeCarbon `EmissionsTracker` starts with the app (FastAPI lifespan) and stops on shutdown,
appending one run to **`emissions.csv`** in the working directory and logging the total
`kg CO₂eq`. The tracker is wired in [`app/main.py`](app/main.py) and configured in
[`app/config.py`](app/config.py):

| Variable | Default | Purpose |
|---|---|---|
| `ONEMOBILE_TRACK_EMISSIONS` | `0` | Enable/disable tracking |
| `ONEMOBILE_EMISSIONS_PROJECT_NAME` | `onemobile-storefront` | `project_name` recorded in the CSV |
| `ONEMOBILE_EMISSIONS_OUTPUT_DIR` | `.` | Directory for `emissions.csv` |
| `ONEMOBILE_EMISSIONS_OUTPUT_FILE` | `emissions.csv` | Output filename |

`emissions.csv` is a generated artifact and is **git-ignored**. If `codecarbon` isn't installed,
setting `ONEMOBILE_TRACK_EMISSIONS=1` logs a warning and the app runs normally. The reference
report was generated locally on Python 3.14 / Windows 11. See
[`docs/ARCHITECTURE.md` §12](docs/ARCHITECTURE.md#12-sustainability--emissions-tracking) for
where it sits in the architecture.

## Endpoints consumed on the gateway

| Storefront action | Backend call |
|---|---|
| Sign in | `POST {issuer}/protocol/openid-connect/token` |
| Place order | `POST /api/v1/orders` |
| Order history / detail | `GET /api/v1/orders`, `GET /api/v1/orders/{id}` |
| Payment status | `GET /api/v1/payments?orderId={id}` |
| Profile / addresses | `GET\|PUT /api/v1/profiles/me`, `POST /api/v1/profiles/me/addresses` |

## License

MIT — see [`LICENSE`](LICENSE).
