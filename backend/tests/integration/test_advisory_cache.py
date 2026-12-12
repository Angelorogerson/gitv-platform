"""AP-2.6: second scan does not load details again; entries older than 24 h are reloaded."""

from datetime import timedelta
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.fakes.advisory_source import RecordedAdvisorySource
from gitv.adapters.postgres.advisory_cache import CachedAdvisorySource
from tests.conftest import FixedClock

OSV = Path(__file__).parents[1] / "fixtures" / "osv"
IDS = ["GHSA-35jh-r3h4-6jhm", "GHSA-29mw-wpgm-hmr9"]


async def test_second_call_uses_cache(engine: AsyncEngine, clock: FixedClock) -> None:
    inner = RecordedAdvisorySource(OSV)
    cache = CachedAdvisorySource(inner, engine, clock)
    first = await cache.get_many(IDS)
    second = await cache.get_many(IDS)
    assert inner.detail_requests == IDS
    assert first == second
    assert second[IDS[0]].aliases == ("CVE-2021-23337",)


async def test_entries_older_than_24_hours_are_reloaded(
    engine: AsyncEngine, clock: FixedClock
) -> None:
    inner = RecordedAdvisorySource(OSV)
    cache = CachedAdvisorySource(inner, engine, clock)
    await cache.get_many(IDS[:1])
    clock.current += timedelta(hours=24, seconds=1)
    await cache.get_many(IDS[:1])
    assert inner.detail_requests == IDS[:1] * 2


async def test_query_is_never_cached(engine: AsyncEngine, clock: FixedClock) -> None:
    inner = RecordedAdvisorySource(OSV)
    inner.unavailable = True
    cache = CachedAdvisorySource(inner, engine, clock)
    try:
        await cache.query([])
    except Exception as exc:
        assert type(exc).__name__ == "AdvisorySourceUnavailableError"
    else:
        raise AssertionError("query must reach the source")
