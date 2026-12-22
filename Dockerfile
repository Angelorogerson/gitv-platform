# GitV application image (ADR-0003, ADR-0009): one origin, one image.
# Stage 1 builds the frontend, stage 2 the Python environment; the runtime
# image contains neither Node nor uv and runs as a non-root user (SEC-15).

FROM node:26-slim@sha256:a74d637856659a6f5bb7e8e815a0c9c0be1901711ae0d0279c1e8a53e8d0c27e AS frontend
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# Example repositories on the start page (AP-4.3); override with --build-arg.
ARG VITE_EXAMPLE_REPOS=https://github.com/Angelorogerson/gitv-demo-npm,https://github.com/Angelorogerson/gitv-demo-python
ENV VITE_EXAMPLE_REPOS=$VITE_EXAMPLE_REPOS
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.13.14@sha256:c27ad011934a5ce853963fef628d402706dac38f6621bf9ccdae416e8fb225e8 AS uv

FROM python:3.13-slim@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534 AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend/src ./src
RUN uv sync --locked --no-dev

FROM python:3.13-slim@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534 AS runtime
RUN useradd --create-home --uid 10001 gitv
WORKDIR /app
COPY --from=build --chown=gitv:gitv /app /app
COPY --chown=gitv:gitv backend/alembic.ini ./alembic.ini
COPY --chown=gitv:gitv backend/migrations ./migrations
COPY --from=frontend --chown=gitv:gitv /web/dist ./static
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 GITV_ENVIRONMENT=production \
    GITV_FRONTEND_DIST=/app/static PORT=8000
USER gitv
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health')"
# Migrations run on start: the free host has no separate release step (ADR-0009).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn gitv.api.app:app --host 0.0.0.0 --port ${PORT} --proxy-headers --no-access-log"]
