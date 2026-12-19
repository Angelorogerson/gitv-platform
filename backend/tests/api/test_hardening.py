"""Hardening of the public instance (AP-7.2, 04 Phase 7 Tests, SEC-12 to SEC-18)."""

import json
import logging
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.fakes.repository_host import FolderRepositoryHost
from gitv.adapters.postgres.read_model import PostgresRateLimiter, PostgresReadModel
from gitv.adapters.postgres.store import PostgresStore
from gitv.api.app import create_app
from gitv.api.container import Container
from gitv.api.logs import JsonFormatter, short_address
from gitv.config import Settings
from tests.api.conftest import NPM_URL, Api
from tests.conftest import FixedClock


async def test_daily_limit_with_fixed_clock(api: Api, clock: FixedClock) -> None:
    api.settings.scans_per_day = 2
    for _ in range(2):
        response = await api.client.post("/api/v1/scans", json={"url": NPM_URL})
        assert response.status_code in (200, 202)
    third = await api.client.post("/api/v1/scans", json={"url": NPM_URL})
    assert (third.status_code, third.json()["code"]) == (429, "daily_limit_exceeded")
    assert int(third.headers["retry-after"]) == 12 * 3600 + 1  # until 00:00 UTC
    clock.current += timedelta(hours=12)
    assert (await api.client.post("/api/v1/scans", json={"url": NPM_URL})).status_code in (
        200,
        202,
    )


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/health"),
        ("GET", "/api/v1/health"),
        ("GET", "/api/v1/scans/999"),
        ("GET", "/api/v1/nothing"),
        ("POST", "/api/v1/scans"),
        ("DELETE", "/api/v1/scans/1"),
        ("GET", "/api/v1/openapi.json"),
        ("GET", "/api/v1/schemas/scan-report.json"),
        ("GET", "/api/v1/auth/session"),
    ],
)
async def test_sec_12_headers_on_every_response(api: Api, method: str, path: str) -> None:
    response = await api.client.request(method, path, json={} if method == "POST" else None)
    headers = response.headers
    assert "default-src 'self'" in headers["content-security-policy"]
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["x-frame-options"] == "DENY"
    expected = "no-store" if path.startswith("/api/") else "no-cache"
    assert headers["cache-control"] == expected


async def test_errors_carry_no_internal_details(api: Api) -> None:
    response = await api.client.post("/api/v1/scans", json={"url": 5})
    body = response.json()
    assert response.status_code == 422
    assert set(body) <= {"type", "title", "status", "code", "detail", "instance", "errors"}
    assert "input" not in json.dumps(body)  # the request value is not echoed back


async def test_sec_14_access_log_has_no_query_and_short_address(
    api: Api, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="gitv.access")
    await api.client.get("/api/v1/scans/999?token=secret-value")
    record = next(r for r in caplog.records if r.name == "gitv.access")
    fields = record.__dict__["fields"]
    assert fields["path"] == "/api/v1/scans/999" and fields["status"] == 404
    line = JsonFormatter().format(record)
    assert "secret-value" not in line and "token" not in line


def test_formatter_drops_secret_fields() -> None:
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "hello", None, None)
    record.fields = {"path": "/a", "github_token": "ghs_x", "Cookie": "c", "status": 200}
    entry = json.loads(JsonFormatter().format(record))
    assert entry["path"] == "/a" and entry["status"] == 200
    assert "github_token" not in entry and "Cookie" not in entry
    assert entry["time"].endswith("Z") and entry["level"] == "info"


@pytest.mark.parametrize(
    ("address", "short"),
    [
        ("192.0.2.17", "192.0.2.0/24"),
        ("2001:db8:1:2::5", "2001:db8:1::/48"),
        ("not-an-ip", "unknown"),
        (None, "unknown"),
    ],
)
def test_addresses_are_shortened(address: str | None, short: str) -> None:
    assert short_address(address) == short


@pytest.fixture
async def read_only(
    app_engine: AsyncEngine, folder: Path, clock: FixedClock
) -> AsyncIterator[httpx.AsyncClient]:
    """Production without any GitHub App key: scans work, writes are refused (03 Abschnitt 9)."""
    settings = Settings(environment="production", worker_enabled=False)
    container = Container(
        settings=settings,
        host=FolderRepositoryHost(folder),
        store=PostgresStore(app_engine),
        read=PostgresReadModel(app_engine),
        limiter=PostgresRateLimiter(app_engine),
        clock=clock,
    )
    app = create_app(settings, container)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://test"
        ) as client,
    ):
        yield client


async def test_starts_read_only_without_app_keys(
    read_only: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    del engine  # cleanup
    session = (await read_only.get("/api/v1/auth/session")).json()
    assert session["authenticated"] is False and session["login_available"] is False
    login = await read_only.get("/api/v1/auth/login")
    assert login.status_code == 503
    scan = await read_only.post("/api/v1/scans", json={"url": NPM_URL})
    assert scan.status_code in (200, 202)
    assert (await read_only.get("/api/v1/docs")).status_code == 404  # no interactive docs
    hsts = (await read_only.get("/health")).headers["strict-transport-security"]
    assert hsts.startswith("max-age=31536000")
    remediation = await read_only.get("/api/v1/findings/1/remediation")
    assert remediation.status_code in (200, 404)


async def test_op_14_old_rate_limit_counters_are_deleted(
    api: Api, clock: FixedClock, engine: AsyncEngine
) -> None:
    await api.client.post("/api/v1/scans", json={"url": NPM_URL})
    clock.current += timedelta(hours=49)
    await api.client.post("/api/v1/scans", json={"url": NPM_URL})
    async with engine.connect() as conn:
        starts = (await conn.execute(text("SELECT window_start FROM rate_limits"))).scalars().all()
    assert starts and min(starts) >= clock.current - timedelta(hours=48)
