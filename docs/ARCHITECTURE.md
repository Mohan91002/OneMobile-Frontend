# OneMobile Storefront — Architecture

**Scope:** the customer storefront — a Python **Backend-for-Frontend (BFF)** built with
FastAPI + Jinja2 that renders the shopping experience and brokers calls to the OneMobile
order-management backend. (The backend platform itself — gateway, order/payment/user
services, Kafka, Keycloak — lives in its own repository and is out of scope here.)

## Table of contents

1. [Context & goals](#1-context--goals)
2. [Container view](#2-container-view)
3. [Why a BFF (and why it owns a catalog)](#3-why-a-bff-and-why-it-owns-a-catalog)
4. [Module map](#4-module-map)
5. [Request & render flow](#5-request--render-flow)
6. [Live order tracking (Saga polling)](#6-live-order-tracking-saga-polling)
7. [Demo vs. live modes](#7-demo-vs-live-modes)
8. [Security model](#8-security-model)
9. [Configuration](#9-configuration)
10. [Testing](#10-testing)
11. [Deployment](#11-deployment)
12. [Sustainability / emissions tracking](#12-sustainability--emissions-tracking)

---

## 1. Context & goals

The storefront lets a customer browse a multi-brand phone catalog, build a cart, sign in,
place an order, and **watch the order Saga settle in real time**. Design goals:

- **Usable with zero backend** — a built-in demo mode simulates the whole Saga in memory.
- **Secure by default** — OAuth2 tokens never reach the browser (see §8).
- **Progressive enhancement** — every flow works without JavaScript (Post/Redirect/Get);
  JS only adds the theme toggle and live status polling.
- **No build step, no image assets** — server-rendered HTML; device artwork is generated SVG.

---

## 2. Container view

```mermaid
graph TB
    subgraph browser[Browser]
      UI[Server-rendered HTML<br/>+ progressive JS<br/>theme toggle · status poller]
    end

    subgraph bff[Storefront BFF — FastAPI :8090]
      R[Routers<br/>storefront · auth · cart<br/>checkout · orders · account]
      W[web.py<br/>Jinja render + flash]
      SV[services.py<br/>live/demo routing]
      CAT[catalog.py<br/>owned product catalog]
      CART[cart.py<br/>session cart]
      PR[presentation.py<br/>status meta + money]
      AU[auth.py<br/>OIDC grants + JWT claims]
      BK[backend.py<br/>async httpx client]
      DM[demo.py<br/>in-memory Saga]
      TS[(tokenstore.py<br/>server-side tokens)]
    end

    subgraph backend[OneMobile backend — live mode only]
      GW[API Gateway]
      KC[Keycloak OIDC]
      US[user-service]
      OS[order-service + Saga]
      PS[payment-service]
    end

    UI -->|HTTP + opaque session cookie| R
    R --> W
    R --> SV
    R --> CART
    W --> CAT
    W --> PR
    SV --> DM
    SV --> BK
    SV --> AU
    AU -. store/refresh tokens .-> TS
    BK -->|Bearer JWT| GW
    AU -->|password / refresh grant| KC
    GW --> US
    GW --> OS
    GW --> PS
```

> Standalone source: [`diagrams/container.mmd`](diagrams/container.mmd).

---

## 3. Why a BFF (and why it owns a catalog)

The OneMobile Order API is **catalog-agnostic**: `POST /api/v1/orders` accepts `sku`, `brand`,
`quantity`, and `unitPrice`. There is no product/catalog service. So the storefront **owns the
merchandising data** ([`app/catalog.py`](../app/catalog.py)) — the curated device list, prices,
specs and brand accents — and composes the backend order/payment/profile APIs behind a single,
browser-friendly surface. The BFF also holds the session and the OAuth tokens (§8).

---

## 4. Module map

| Module | Responsibility |
|---|---|
| [`app/main.py`](../app/main.py) | FastAPI app factory: middleware, static mount, router wiring, error handlers. |
| [`app/config.py`](../app/config.py) | Typed settings from env/`.env` (`pydantic-settings`); `demo`/`live`/`auto` mode. |
| [`app/catalog.py`](../app/catalog.py) | The product catalog + query/featured/price helpers (owned by the storefront). |
| [`app/auth.py`](../app/auth.py) | Keycloak OAuth2 password-grant + refresh; JWT claim extraction. |
| [`app/tokenstore.py`](../app/tokenstore.py) | Server-side token store; only an opaque id goes in the cookie. |
| [`app/backend.py`](../app/backend.py) | Async `httpx` client to the API gateway (orders/payments/profiles). |
| [`app/demo.py`](../app/demo.py) | In-memory users + Saga simulation (settles over ~6–8s). |
| [`app/services.py`](../app/services.py) | One API for the routers; routes live vs. demo, pinned per session at login. |
| [`app/cart.py`](../app/cart.py) | Session-backed cart; re-resolves prices from the catalog at read time. |
| [`app/presentation.py`](../app/presentation.py) | Status metadata (label/tone/icon), progress, money formatting (Jinja globals). |
| [`app/web.py`](../app/web.py) | Jinja environment, `render()` with common context, flash messages. |
| [`app/routers/`](../app/routers) | HTTP routes: `storefront`, `auth`, `cart`, `checkout`, `orders`, `account`. |
| [`app/templates/`](../app/templates) | Jinja2 pages + partials (`base`, catalog/product/cart/checkout/orders/account, `order_status`). |
| [`app/static/`](../app/static) | CSS, the progressive-enhancement `app.js`, favicon. |
| [`devtools/mock_backend.py`](../devtools/mock_backend.py) | Local OIDC + gateway stand-in for live-mode tests without the Java stack. |

---

## 5. Request & render flow

Every page is server-rendered. [`web.render()`](../app/web.py) injects common context
(current user, cart count, demo flag, flash messages) into the Jinja template. Write actions
use **Post/Redirect/Get**, so the app is fully functional without JavaScript.

```mermaid
graph LR
    H[Home] --> C[Catalog<br/>filter · search · sort]
    C --> P[Product detail]
    P -->|Add to bag| BAG[Cart<br/>qty steppers]
    H --> BAG
    BAG --> CO[Checkout<br/>pick payment method]
    CO -->|place order| OD[Order detail<br/>live tracking]
    OD -->|poll status| OD
```

> Standalone source: [`diagrams/checkout-flow.mmd`](diagrams/checkout-flow.mmd).

---

## 6. Live order tracking (Saga polling)

After checkout, the order page embeds a status card that polls itself
(`/orders/{id}/status`) every ~1.5s until the order settles. The poller stops when the order
reaches a terminal state (`CONFIRMED` / `FAILED` / `CANCELLED`).

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant SF as Storefront BFF
    participant GW as API Gateway (live)
    participant OS as Order / Payment (Saga)

    B->>SF: POST /checkout (payment method token)
    SF->>SF: build PlaceOrderRequest from the session cart
    alt demo mode
        SF->>SF: demo.place_order() — in-memory Saga
    else live mode
        SF->>GW: POST /api/v1/orders (Bearer JWT)
        GW->>OS: start Saga
    end
    SF-->>B: 303 → /orders/{id}

    loop every ~1.5s while status is live
        B->>SF: GET /orders/{id}/status
        alt demo mode
            SF->>SF: project Saga state from elapsed time
        else live mode
            SF->>GW: GET order + payment
        end
        SF-->>B: status partial (CREATED→INVENTORY_RESERVED→PAYMENT_PENDING→CONFIRMED,<br/>or COMPENSATING→FAILED)
    end
```

> Standalone source: [`diagrams/order-saga-sequence.mmd`](diagrams/order-saga-sequence.mmd).

The happy path is `CREATED → INVENTORY_RESERVED → PAYMENT_PENDING → CONFIRMED`; choosing the
"always declines" demo card drives `… → COMPENSATING → FAILED` with the inventory reservation
released. Status labels/tones and the progress bar come from
[`app/presentation.py`](../app/presentation.py).

---

## 7. Demo vs. live modes

`ONEMOBILE_MODE` selects the data source; the decision is made **once, at login**, and pinned
on the session.

| Mode | Behaviour |
|---|---|
| `demo` (default) | Everything is in-memory ([`app/demo.py`](../app/demo.py)); no backend needed. |
| `live` | Authenticates against Keycloak and calls the API gateway over HTTP. |
| `auto` | Prefers live; if Keycloak/gateway is unreachable at login, transparently falls back to demo. |

---

## 8. Security model

The storefront is the **only** party that ever holds a JWT:

1. The browser signs in with username/password; the BFF performs the OAuth2 **password grant**
   against Keycloak ([`app/auth.py`](../app/auth.py)).
2. The returned access/refresh tokens are saved **server-side** in
   [`app/tokenstore.py`](../app/tokenstore.py). Only an **opaque id** (`tid`) is written into
   the signed session cookie — the JWT never leaves the server.
3. Access tokens are refreshed lazily before each live backend call.

This "token-handler" BFF pattern keeps tokens out of reach of browser JS/XSS. The
[`test_live_integration.py`](../tests/test_live_integration.py) suite asserts the session cookie
contains no `access_token` / JWT claims.

---

## 9. Configuration

All settings come from env / `.env` (see [`.env.example`](../.env.example)):

| Variable | Default | Purpose |
|---|---|---|
| `ONEMOBILE_MODE` | `demo` | `demo` \| `live` \| `auto` |
| `ONEMOBILE_PORT` | `8090` | Listen port |
| `ONEMOBILE_SESSION_SECRET` | *(dev default)* | Signs the session cookie — **change in production** |
| `ONEMOBILE_GATEWAY_URL` | `http://localhost:8080` | API gateway (live/auto) |
| `ONEMOBILE_OIDC_ISSUER` | `http://localhost:8180/realms/onemobile` | Keycloak realm |
| `ONEMOBILE_OIDC_CLIENT_ID` | `onemobile-web` | Public OIDC client |
| `ONEMOBILE_TRACK_EMISSIONS` | `0` | Opt-in CodeCarbon energy/CO₂ tracking (§12) |

---

## 10. Testing

- [`tests/test_smoke.py`](../tests/test_smoke.py) — end-to-end demo flow (browse → login → cart
  → checkout → order tracking → account), with the Saga clock back-dated instead of sleeping.
- [`tests/test_live_integration.py`](../tests/test_live_integration.py) — real OAuth2 + HTTP
  against [`devtools/mock_backend.py`](../devtools/mock_backend.py); asserts the JWT stays server-side.
- Unit tests: `test_catalog.py`, `test_cart.py`, `test_demo_saga.py`, `test_presentation.py`.

Run everything with `python -m pytest`.

---

## 11. Deployment

A multi-stage [`Dockerfile`](../Dockerfile) builds a slim non-root image (on the
`python:3.14-slim` base) running `uvicorn app.main:app` on `:8090`, with a `/healthz`
HEALTHCHECK. [`docker-compose.yml`](../docker-compose.yml) runs it standalone in demo mode.

---

## 12. Sustainability / emissions tracking

The storefront can measure its **own energy consumption and carbon footprint** using
[CodeCarbon](https://codecarbon.io). This is a **cross-cutting, opt-in concern** — it observes
the process rather than participating in any request flow, so it lives entirely in the app
factory and touches none of the routers or services.

- **Lifecycle** — [`app/main.py`](../app/main.py) owns a FastAPI **lifespan**. On startup it
  calls `_start_emissions_tracker(settings)`; on shutdown `_stop_emissions_tracker(...)`. The
  tracker samples power periodically for the life of the process and, on stop, appends one row
  (duration, energy, `emissions` in kg CO₂eq, host/region metadata) to the output CSV.
- **Configuration** — [`app/config.py`](../app/config.py) adds `track_emissions`,
  `emissions_project_name`, `emissions_output_dir`, `emissions_output_file` (env-prefixed
  `ONEMOBILE_`, see §9). Tracking is **off by default**; enable with
  `ONEMOBILE_TRACK_EMISSIONS=1`.
- **Optional dependency** — `codecarbon` is imported lazily inside the tracker helper. If it's
  not installed the app logs a warning and continues, so the dependency is effectively optional
  even though it's listed in [`requirements.txt`](../requirements.txt).
- **Output** — the report is written to `emissions.csv` (git-ignored). The reference report was
  generated locally on Python 3.14 / Windows 11.

```mermaid
graph LR
    S[App startup<br/>lifespan] -->|track_emissions?| T{enabled +<br/>codecarbon installed}
    T -->|yes| ST[EmissionsTracker.start]
    T -->|no| SK[skip · log warning if missing]
    ST --> RUN[serve requests · periodic power sampling]
    RUN --> SH[App shutdown]
    SH --> STOP[EmissionsTracker.stop<br/>→ append emissions.csv · log kg CO₂eq]
```
