# syntax=docker/dockerfile:1
# Imagen del backend (api + worker). Bases multi-arquitectura (amd64 + arm64).

FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"
COPY --from=ghcr.io/astral-sh/uv:0.5.11 /uv /usr/local/bin/uv
RUN useradd --create-home --uid 10001 app
WORKDIR /app

# --- Desarrollo y tests: incluye las dependencias de dev ---
FROM base AS dev
ENV RUFF_CACHE_DIR=/tmp/ruff-cache
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
COPY . .
# Modelo de categorización (CU-05): se entrena acá, determinista, y no se versiona en git.
RUN python -m app.ml.entrenar --salida /opt/fluxus/modelos
USER app
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"]

# --- Producción: sin dependencias de dev ---
FROM base AS prod
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev
COPY . .
RUN python -m app.ml.entrenar --salida /opt/fluxus/modelos
USER app
EXPOSE 8000
# migrar (y no "alembic upgrade head"): después de un rollback la base puede tener una
# migración que esta imagen no conoce, y eso no debe impedir el arranque (ADR-0020).
CMD ["sh", "-c", "python -m app.scripts.migrar && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
