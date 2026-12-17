"""FastAPI application: API under /api/v1, built frontend under / (ADR-0003)."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from gitv import __version__
from gitv.adapters.fakes.advisory_source import RecordedAdvisorySource
from gitv.adapters.fakes.identity import FakeIdentity, FakeInstallations
from gitv.adapters.fakes.remediation_host import FakeRemediationHost
from gitv.adapters.fakes.repository_host import FolderRepositoryHost
from gitv.adapters.github.app import GitHubApp, GitHubOAuth, GitHubRemediation
from gitv.adapters.github.client import GitHubRepositoryHost
from gitv.adapters.osv.client import OsvAdvisorySource
from gitv.adapters.postgres.accounts import PostgresAccounts
from gitv.adapters.postgres.advisory_cache import CachedAdvisorySource
from gitv.adapters.postgres.db import create_engine
from gitv.adapters.postgres.read_model import PostgresRateLimiter, PostgresReadModel
from gitv.adapters.postgres.remediations import PostgresRemediations
from gitv.adapters.postgres.states import PostgresFindingStates
from gitv.adapters.postgres.store import PostgresStore
from gitv.api import auth, logs, problems, remediation_routes, state_routes
from gitv.api.container import Container
from gitv.api.routes import router
from gitv.api.security import SecurityHeaders
from gitv.config import Settings, get_settings
from gitv.jobs.worker import ScanWorker
from gitv.ports.advisory_source import AdvisorySource
from gitv.ports.clock import Clock, SystemClock
from gitv.ports.identity import IdentityProvider, InstallationDirectory
from gitv.ports.remediation_host import RemediationHost
from gitv.ports.repository_host import RepositoryHost
from gitv.services.scan_service import ScanService


def create_app(
    settings: Settings | None = None,
    container: Container | None = None,
    advisories: AdvisorySource | None = None,
    container_factory: Callable[[], Awaitable[Container]] | None = None,
) -> FastAPI:
    """Build the application. Tests pass a ready container; production wires real adapters."""
    settings = settings or get_settings()
    production = settings.environment == "production"

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if container is not None or container_factory is not None:
            app.state.container = container or await container_factory()  # type: ignore[misc]
            yield
            return
        if not settings.database_url:
            app.state.container = None
            yield
            return
        engine = create_engine(settings.database_url, settings.database_role)
        if production and settings.database_role is None:
            logging.getLogger(__name__).warning(
                "GITV_DATABASE_ROLE is not set: the app runs as the database owner and could "
                "change the audit trail; set it to gitv_app (migration 0003)"
            )
        token = settings.github_token.get_secret_value() if settings.github_token else None
        if production and token is None:
            logging.getLogger(__name__).warning(
                "GITV_GITHUB_TOKEN is not set: GitHub allows 60 requests per hour per IP, "
                "and hosted services share outbound IPs, so scans will fail with rate_limited"
            )
        async with (
            GitHubRepositoryHost.create_client() as github_client,
            OsvAdvisorySource.create_client() as osv_client,
        ):
            clock = SystemClock()
            host: RepositoryHost = GitHubRepositoryHost(github_client, token)
            if settings.fake_repos_dir:
                host = FolderRepositoryHost(Path(settings.fake_repos_dir))
            store = PostgresStore(engine)
            source = advisories or CachedAdvisorySource(
                OsvAdvisorySource(osv_client), engine, clock
            )
            if settings.fake_osv_dir:
                source = RecordedAdvisorySource(Path(settings.fake_osv_dir))
            installations = _installations(settings, github_client)
            app.state.container = Container(
                settings=settings,
                host=host,
                store=store,
                read=PostgresReadModel(engine),
                limiter=PostgresRateLimiter(engine),
                clock=clock,
                accounts=PostgresAccounts(engine),
                states=PostgresFindingStates(engine),
                identity=_identity(settings, github_client),
                installations=installations,
                remediations=PostgresRemediations(engine),
                writer=_writer(settings, installations, github_client, clock),
            )
            stop = asyncio.Event()
            task = None
            if settings.worker_enabled:
                worker = ScanWorker(store, ScanService(host, source, store, clock), clock)
                task = asyncio.create_task(worker.run_forever(stop))
            try:
                yield
            finally:
                stop.set()
                if task is not None:
                    await task
                await engine.dispose()

    app = FastAPI(
        title="GitV",
        version=__version__,
        lifespan=lifespan,
        openapi_url="/api/v1/openapi.json",
        docs_url=None if production else "/api/v1/docs",
        redoc_url=None,
    )
    logs.configure(production)
    problems.install(app)
    app.add_middleware(SecurityHeaders, production=production)
    app.add_middleware(logs.RequestLog, trusted_proxy_hops=settings.trusted_proxy_hops)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.include_router(router)
    app.include_router(auth.router)
    app.include_router(state_routes.router)
    app.include_router(remediation_routes.router)

    @app.get("/health", include_in_schema=False)
    async def health() -> dict[str, str]:
        """Liveness for the host's health check (04 Phase 0)."""
        return {"status": "ok", "version": __version__}

    if settings.frontend_dist and Path(settings.frontend_dist).is_dir():
        _mount_frontend(app, Path(settings.frontend_dist))
    return app


def _identity(settings: Settings, client: httpx.AsyncClient) -> IdentityProvider | None:
    if settings.fake_login:
        return FakeIdentity(settings.fake_login)
    if settings.github_app_client_id and settings.github_app_client_secret:
        secret = settings.github_app_client_secret.get_secret_value()
        return GitHubOAuth(client, settings.github_app_client_id, secret)
    return None


def _installations(settings: Settings, client: httpx.AsyncClient) -> InstallationDirectory | None:
    if settings.fake_login:
        owners = {o.strip() for o in settings.fake_installed_owners.split(",") if o.strip()}
        return FakeInstallations(owners)
    if settings.github_app_id and settings.github_app_private_key:
        key = settings.github_app_private_key.get_secret_value().replace("\\n", "\n")
        return GitHubApp(client, settings.github_app_id, key)
    return None


def _writer(
    settings: Settings,
    installations: InstallationDirectory | None,
    client: httpx.AsyncClient,
    clock: Clock,
) -> RemediationHost | None:
    if settings.fake_login:
        return FakeRemediationHost()
    if isinstance(installations, GitHubApp):
        return GitHubRemediation(client, installations, clock)
    return None


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    index = dist / "index.html"
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def spa(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise problems.ProblemError(404, "not_found", "Not found")
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(dist.resolve()):
            return FileResponse(candidate)
        return FileResponse(index)


app = create_app()
