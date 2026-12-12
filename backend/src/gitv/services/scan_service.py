"""Run one scan only through ports (AP-3.3, sequence in 03 section 4)."""

import logging

from gitv.domain.dependencies.parse import unique_components
from gitv.domain.findings.detect import detect_findings
from gitv.domain.repository.ref import RepoRef
from gitv.ports.advisory_source import AdvisorySource, AdvisorySourceUnavailableError
from gitv.ports.clock import Clock
from gitv.ports.repository_host import (
    RateLimitedError,
    RepositoryHost,
    RepositoryHostUnavailableError,
    RepositoryNotFoundError,
)
from gitv.ports.store import ScanRecord, Store
from gitv.services.collect import collect_at

log = logging.getLogger(__name__)


class ScanService:
    def __init__(
        self, host: RepositoryHost, advisories: AdvisorySource, store: Store, clock: Clock
    ) -> None:
        self._host = host
        self._advisories = advisories
        self._store = store
        self._clock = clock

    async def run(self, scan: ScanRecord) -> None:
        try:
            repository = await self._host.get_repository(RepoRef(scan.owner, scan.name))
            collected = await collect_at(self._host, repository, scan.commit_sha)
            findings = []
            if not collected.no_supported_manifests:
                components = unique_components(collected.occurrences)
                ids = await self._advisories.query(components)
                details = await self._advisories.get_many([i for f in ids.values() for i in f])
                findings = detect_findings(collected.occurrences, ids, details)
            await self._store.complete_scan(scan, collected, findings, self._clock.now())
        except RateLimitedError as exc:
            await self._store.fail_scan(scan.id, exc.code, self._clock.now(), exc.reset_at)
        except (
            RepositoryNotFoundError,
            RepositoryHostUnavailableError,
            AdvisorySourceUnavailableError,
        ) as exc:
            await self._store.fail_scan(scan.id, exc.code, self._clock.now())
        except Exception:
            log.exception("scan %s failed", scan.id)
            await self._store.fail_scan(scan.id, "internal_error", self._clock.now())
