"""Scan worker inside the web process (AP-3.3, ADR-0008: PostgreSQL as queue)."""

import asyncio
import contextlib
import logging
from datetime import timedelta

from gitv.ports.clock import Clock
from gitv.ports.store import Store
from gitv.services.scan_service import ScanService

log = logging.getLogger(__name__)
STALE_AFTER = timedelta(minutes=5)


class ScanWorker:
    def __init__(
        self, store: Store, service: ScanService, clock: Clock, poll_seconds: float = 1.0
    ) -> None:
        self._store = store
        self._service = service
        self._clock = clock
        self._poll = poll_seconds

    async def run_once(self) -> bool:
        """Take and run one scan; False when the queue is empty."""
        now = self._clock.now()
        await self._store.requeue_stale(now, now - STALE_AFTER)
        scan = await self._store.claim_next_scan(now)
        if scan is None:
            return False
        await self._service.run(scan)
        return True

    async def run_forever(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                worked = await self.run_once()
            except Exception:
                log.exception("worker loop error")
                worked = False
            if not worked:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(stop.wait(), timeout=self._poll)
