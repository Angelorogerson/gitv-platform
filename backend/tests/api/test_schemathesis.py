"""AP-4.2: property-based API tests from the OpenAPI description; no case may give 5xx."""

import shutil
from pathlib import Path

import pytest
import schemathesis
from hypothesis import HealthCheck, settings

from gitv.adapters.fakes.identity import FakeIdentity, FakeInstallations
from gitv.adapters.fakes.remediation_host import FakeRemediationHost
from gitv.adapters.fakes.repository_host import FolderRepositoryHost
from gitv.adapters.postgres.accounts import PostgresAccounts
from gitv.adapters.postgres.db import create_engine
from gitv.adapters.postgres.read_model import PostgresRateLimiter, PostgresReadModel
from gitv.adapters.postgres.remediations import PostgresRemediations
from gitv.adapters.postgres.states import PostgresFindingStates
from gitv.adapters.postgres.store import PostgresStore
from gitv.api.app import create_app
from gitv.api.container import Container
from gitv.config import Settings
from tests.conftest import APP_ROLE, FixedClock

FIXTURES = Path(__file__).parents[1] / "fixtures"


@pytest.fixture(scope="module")
def api_schema(
    database_url: str, tmp_path_factory: pytest.TempPathFactory
) -> schemathesis.BaseSchema:
    root = tmp_path_factory.mktemp("repos")
    (root / "demo" / "npm").mkdir(parents=True)
    shutil.copy(FIXTURES / "lockfiles" / "demo-npm" / "package-lock.json", root / "demo" / "npm")
    settings_ = Settings(worker_enabled=False, scans_per_hour_per_ip=10_000, scans_per_day=10_000)

    async def factory() -> Container:
        engine = create_engine(database_url, APP_ROLE)
        return Container(
            settings=settings_,
            host=FolderRepositoryHost(root),
            store=PostgresStore(engine),
            read=PostgresReadModel(engine),
            limiter=PostgresRateLimiter(engine),
            clock=FixedClock(),
            accounts=PostgresAccounts(engine),
            states=PostgresFindingStates(engine),
            identity=FakeIdentity("alice"),
            installations=FakeInstallations({"demo"}),
            remediations=PostgresRemediations(engine),
            writer=FakeRemediationHost(),
        )

    app = create_app(settings_, container_factory=factory)
    return schemathesis.openapi.from_asgi("/api/v1/openapi.json", app)


schema = schemathesis.pytest.from_fixture("api_schema")


@schema.parametrize()
@settings(max_examples=25, deadline=None, suppress_health_check=list(HealthCheck))
def test_no_server_errors(case: schemathesis.Case) -> None:
    response = case.call()
    assert response.status_code < 500, (case.path, case.method, response.text[:300])
