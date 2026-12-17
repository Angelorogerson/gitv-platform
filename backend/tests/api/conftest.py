"""API tests: real app and PostgreSQL, fakes for GitHub and OSV."""

import shutil
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.fakes.advisory_source import RecordedAdvisorySource
from gitv.adapters.fakes.identity import FakeIdentity, FakeInstallations
from gitv.adapters.fakes.remediation_host import FakeRemediationHost
from gitv.adapters.fakes.repository_host import FolderRepositoryHost
from gitv.adapters.postgres.accounts import PostgresAccounts
from gitv.adapters.postgres.read_model import PostgresRateLimiter, PostgresReadModel
from gitv.adapters.postgres.remediations import PostgresRemediations
from gitv.adapters.postgres.states import PostgresFindingStates
from gitv.adapters.postgres.store import PostgresStore
from gitv.api.app import create_app
from gitv.api.container import Container
from gitv.config import Settings
from gitv.jobs.worker import ScanWorker
from gitv.services.scan_service import ScanService
from tests.conftest import FixedClock

FIXTURES = Path(__file__).parents[1] / "fixtures"
NPM_URL = "https://github.com/demo/npm"
FAKE_LOGIN = "alice"


class Api:
    def __init__(
        self,
        client: httpx.AsyncClient,
        worker: ScanWorker,
        folder: Path,
        writer: FakeRemediationHost,
    ) -> None:
        self.client, self.worker, self.folder, self.writer = client, worker, folder, writer
        self.settings = Settings()

    async def scan(self, url: str = NPM_URL) -> dict[str, object]:
        response = await self.client.post("/api/v1/scans", json={"url": url})
        assert response.status_code in (200, 202), response.text
        await self.worker.run_once()
        result = await self.client.get(f"/api/v1/scans/{response.json()['id']}")
        data: dict[str, object] = result.json()
        return data

    async def sign_in(self) -> str:
        """Full fake flow: login redirect, callback with state cookie; returns the CSRF token."""
        start = await self.client.get("/api/v1/auth/login")
        assert start.status_code == 302, start.text
        back = await self.client.get(start.headers["location"])
        assert back.status_code == 302, back.text
        me = await self.client.get("/api/v1/me")
        assert me.status_code == 200, me.text
        token: str = me.json()["csrf_token"]
        return token

    async def first_finding_id(self) -> int:
        scan = await self.scan()
        page = await self.client.get(f"/api/v1/scans/{scan['id']}/findings")
        finding_id: int = page.json()["items"][0]["id"]
        return finding_id


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    for demo, name, filename in (
        ("demo-npm", "npm", "package-lock.json"),
        ("demo-python", "python", "uv.lock"),
    ):
        target = tmp_path / "demo" / name
        target.mkdir(parents=True)
        shutil.copy(FIXTURES / "lockfiles" / demo / filename, target)
    (tmp_path / "demo" / "empty").mkdir()
    (tmp_path / "demo" / "empty" / "yarn.lock").write_text("")
    return tmp_path


@pytest.fixture
async def api(
    engine: AsyncEngine, app_engine: AsyncEngine, folder: Path, clock: FixedClock
) -> AsyncIterator[Api]:
    """The app runs as ``gitv_app``; ``engine`` (owner) only cleans up afterwards."""
    del engine  # requested for its cleanup only
    settings = Settings(environment="development", worker_enabled=False, scans_per_hour_per_ip=5)
    host = FolderRepositoryHost(folder)
    store = PostgresStore(app_engine)
    writer = FakeRemediationHost()
    container = Container(
        settings=settings,
        host=host,
        store=store,
        read=PostgresReadModel(app_engine),
        limiter=PostgresRateLimiter(app_engine),
        clock=clock,
        accounts=PostgresAccounts(app_engine),
        states=PostgresFindingStates(app_engine),
        identity=FakeIdentity(FAKE_LOGIN),
        installations=FakeInstallations({"demo"}),
        remediations=PostgresRemediations(app_engine),
        writer=writer,
    )
    osv = RecordedAdvisorySource(FIXTURES / "osv")
    worker = ScanWorker(store, ScanService(host, osv, store, clock), clock)
    app: FastAPI = create_app(settings, container)
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="https://test") as client,
    ):
        result = Api(client, worker, folder, writer)
        result.settings = settings
        yield result
