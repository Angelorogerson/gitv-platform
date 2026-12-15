"""Shared fixtures. Database tests start PostgreSQL 17 with Testcontainers (needs Docker)."""

import asyncio
import os
import sys
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from testcontainers.community.postgres import PostgresContainer

from gitv.adapters.postgres.db import create_engine

BACKEND = Path(__file__).parents[1]

if sys.platform == "win32":  # psycopg async cannot use the Proactor loop (local runs only)
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


class FixedClock:
    def __init__(self, now: datetime | None = None) -> None:
        self.current = now or datetime(2026, 12, 12, 12, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock()


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    with PostgresContainer("postgres:17", driver=None) as postgres:
        url = postgres.get_connection_url()
        config = Config(str(BACKEND / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND / "migrations"))
        _upgrade(config, url)
        yield url


def _upgrade(config: Config, url: str) -> None:
    previous = os.environ.get("GITV_DATABASE_URL")
    os.environ["GITV_DATABASE_URL"] = url
    from gitv.config import get_settings

    get_settings.cache_clear()
    try:
        command.upgrade(config, "head")
    finally:
        if previous is None:
            os.environ.pop("GITV_DATABASE_URL", None)
        else:
            os.environ["GITV_DATABASE_URL"] = previous
        get_settings.cache_clear()


APP_ROLE = "gitv_app"  # migration 0003


@pytest.fixture
async def app_engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    """Engine as the running app uses it: restricted role (SEC-09).

    Cleanup stays with ``engine`` (owner rights).
    """
    engine = create_engine(database_url, APP_ROLE)
    yield engine
    await engine.dispose()


@pytest.fixture
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(database_url)
    yield engine
    async with engine.begin() as conn:
        tables = await conn.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        )
        names = [row[0] for row in tables if row[0] != "alembic_version"]
        if names:  # replica role skips the append-only trigger of audit_events (tests only)
            await conn.execute(text("SET LOCAL session_replication_role = replica"))
            await conn.execute(text(f"TRUNCATE {', '.join(names)} CASCADE"))
    await engine.dispose()
