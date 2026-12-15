"""API tests: real app and PostgreSQL, fakes for GitHub and OSV."""

import shutil
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.fakes.advisory_source import RecordedAdvisorySource
from gitv.adapters.fakes.repository_host import FolderRepositoryHost
from gitv.adapters.postgres.read_model import PostgresRateLimiter, PostgresReadModel
from gitv.adapters.postgres.store import PostgresStore
from gitv.api.app import create_app
from gitv.api.container import Container
from gitv.config import Settings
from gitv.jobs.worker import ScanWorker
from gitv.services.scan_service import ScanService
from tests.conftest import FixedClock

FIXTURES = Path(__file__).parents[1] / "fixtures"
NPM_URL = "https://github.com/demo/npm"


class Api:
    def __init__(self, client: httpx.AsyncClient, worker: ScanWorker, folder: Path) -> None:
        self.client, self.worker, self.folder = client, worker, folder

    async def scan(self, url: str = NPM_URL) -> dict[str, object]:
        response = await self.client.post("/api/v1/scans", json={"url": url})
        assert response.status_code in (200, 202), response.text
        await self.worker.run_once()
        result = await self.client.get(f"/api/v1/scans/{response.json()['id']}")
        data: dict[str, object] = result.json()
        return data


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
    container = Container(
        settings=settings,
        host=host,
        store=store,
        read=PostgresReadModel(app_engine),
        limiter=PostgresRateLimiter(app_engine),
        clock=clock,
    )
    osv = RecordedAdvisorySource(FIXTURES / "osv")
    worker = ScanWorker(store, ScanService(host, osv, store, clock), clock)
    app: FastAPI = create_app(settings, container)
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        yield Api(client, worker, folder)
