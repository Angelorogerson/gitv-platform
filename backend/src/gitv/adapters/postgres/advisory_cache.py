"""Cache for OSV details as a decorator around AdvisorySource (AP-2.6).

Entries older than 24 hours are loaded again. The batch query itself is never
cached: whether a version is affected is decided by OSV on every scan (FR-VI-02).
"""

from collections.abc import Sequence
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.postgres.tables import advisories
from gitv.domain.advisories.models import Advisory, advisory_from_osv
from gitv.domain.dependencies.models import Component
from gitv.ports.advisory_source import AdvisorySource
from gitv.ports.clock import Clock

TTL = timedelta(hours=24)


class CachedAdvisorySource:
    def __init__(self, inner: AdvisorySource, engine: AsyncEngine, clock: Clock) -> None:
        self._inner = inner
        self._engine = engine
        self._clock = clock

    async def query(self, components: Sequence[Component]) -> dict[str, list[str]]:
        return await self._inner.query(components)

    async def get_many(self, ids: Sequence[str]) -> dict[str, Advisory]:
        wanted = list(dict.fromkeys(ids))
        if not wanted:
            return {}
        now = self._clock.now()
        async with self._engine.connect() as conn:
            rows = await conn.execute(
                select(advisories.c.osv_id, advisories.c.payload).where(
                    advisories.c.osv_id.in_(wanted), advisories.c.fetched_at > now - TTL
                )
            )
            cached = {row.osv_id: advisory_from_osv(row.payload) for row in rows}
        missing = [i for i in wanted if i not in cached]
        if missing:
            fresh = await self._inner.get_many(missing)
            async with self._engine.begin() as conn:
                for osv_id, advisory in fresh.items():
                    values = {
                        "osv_id": osv_id,
                        "modified": advisory.modified,
                        "payload": dict(advisory.payload),
                        "fetched_at": now,
                    }
                    statement = insert(advisories).values(values)
                    await conn.execute(
                        statement.on_conflict_do_update(
                            index_elements=[advisories.c.osv_id],
                            set_={k: statement.excluded[k] for k in values if k != "osv_id"},
                        )
                    )
            cached.update(fresh)
        return {i: cached[i] for i in wanted}
