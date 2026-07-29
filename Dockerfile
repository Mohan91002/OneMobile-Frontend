# syntax=docker/dockerfile:1
# ---- Multi-stage build for the OneMobile storefront (FastAPI BFF) ----

# 1) Build deps into a wheel cache / user site
FROM python:3.14-slim AS builder
WORKDIR /build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

# 2) Slim runtime image
FROM python:3.14-slim AS runtime
LABEL org.opencontainers.image.title="OneMobile Storefront" \
      org.opencontainers.image.description="Python full-stack (FastAPI) BFF storefront for the OneMobile platform"

# Non-root user
RUN useradd --create-home --uid 10001 appuser
WORKDIR /app

COPY --from=builder /install /usr/local
COPY app ./app
COPY run.py ./

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ONEMOBILE_HOST=0.0.0.0 \
    ONEMOBILE_PORT=8090 \
    ONEMOBILE_MODE=demo

USER appuser
EXPOSE 8090

HEALTHCHECK --interval=30s --timeout=4s --start-period=8s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8090/healthz').status==200 else 1)"

# Production server (no autoreload). Tune workers via env if needed.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8090"]
