"""AP-5.4, SEC-09: migrations run by a non-superuser owner, as on Neon.

Roles belong to the whole cluster, so this test starts its own PostgreSQL: there the
owner (CREATEROLE, no superuser) creates gitv_app itself in 0003. Since PostgreSQL 16
that leaves the owner without the SET option; 0006 must grant it so the application
can switch to gitv_app.
"""

from collections.abc import Iterator

import psycopg
import pytest
from alembic.config import Config
from sqlalchemy import text
from testcontainers.community.postgres import PostgresContainer

from gitv.adapters.postgres.db import create_engine
from tests.conftest import APP_ROLE, BACKEND, _upgrade

OWNER = "owner_like_neon"
SECRET = "owner-test-only"  # throwaway container


@pytest.fixture(scope="module")
def owner_url() -> Iterator[str]:
    with PostgresContainer("postgres:17", driver=None) as postgres:
        admin = postgres.get_connection_url()
        with psycopg.connect(admin, autocommit=True) as conn:
            conn.execute(f"CREATE ROLE {OWNER} LOGIN CREATEROLE PASSWORD '{SECRET}'")
            conn.execute(f"CREATE DATABASE gitv OWNER {OWNER}")
        host = postgres.get_container_host_ip()
        port = postgres.get_exposed_port(5432)
        url = f"postgresql://{OWNER}:{SECRET}@{host}:{port}/gitv"
        config = Config(str(BACKEND / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND / "migrations"))
        _upgrade(config, url)
        yield url


def test_owner_without_superuser_may_set_app_role(owner_url: str) -> None:
    with psycopg.connect(owner_url) as conn:
        row = conn.execute(
            "SELECT rolsuper, pg_has_role(current_user, %s, 'SET') FROM pg_roles"
            " WHERE rolname = current_user",
            (APP_ROLE,),
        ).fetchone()
    assert row == (False, True)


async def test_application_engine_runs_as_app_role(owner_url: str) -> None:
    engine = create_engine(owner_url, APP_ROLE)
    try:
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT current_user")) == APP_ROLE
            assert await conn.scalar(text("SELECT count(*) FROM scans")) == 0
            assert await conn.scalar(text("SELECT count(*) FROM remediations")) == 0
    finally:
        await engine.dispose()
