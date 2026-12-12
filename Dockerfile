# GitV application image (ADR-0003: one origin, one image).
# Phase 0: backend with /health. The frontend build is added in AP-4.6.

FROM ghcr.io/astral-sh/uv:0.13.14 AS uv

FROM python:3.13-slim AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend/src ./src
RUN uv sync --locked --no-dev

FROM python:3.13-slim AS runtime
RUN useradd --create-home --uid 10001 gitv
WORKDIR /app
COPY --from=build --chown=gitv:gitv /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 GITV_ENVIRONMENT=production PORT=8000
USER gitv
EXPOSE 8000
CMD ["sh", "-c", "uvicorn gitv.api.app:app --host 0.0.0.0 --port ${PORT}"]
