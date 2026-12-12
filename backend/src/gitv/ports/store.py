"""Store port: scans, findings and the audit trail (AP-3.1)."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from gitv.domain.findings.compare import FindingSnapshot
from gitv.domain.findings.detect import DetectedFinding
from gitv.ports.repository_host import RepositoryInfo
from gitv.services.collect import CollectedDependencies

QUEUED, RUNNING, FINISHED = "queued", "running", "finished"
COMPLETED = "completed"
NO_SUPPORTED_MANIFESTS = "no_supported_manifests"
REUSABLE_OUTCOMES = frozenset({COMPLETED, NO_SUPPORTED_MANIFESTS})


@dataclass(frozen=True, slots=True)
class ScanRecord:
    id: int
    repository_id: int
    owner: str
    name: str
    commit_sha: str
    trigger: str
    status: str
    outcome: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    attempts: int
    gitv_version: str
    reset_at: datetime | None = None
    notices: list[dict[str, Any]] = field(default_factory=list)
    lockfiles: list[str] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ScanSnapshot:
    findings: list[FindingSnapshot]
    packages: list[tuple[str, str, str]]  # ecosystem, name, version


class Store(Protocol):
    async def upsert_repository(self, info: RepositoryInfo) -> int: ...

    async def find_reusable_scan(
        self, repository_id: int, commit_sha: str, trigger: str
    ) -> ScanRecord | None: ...

    async def create_scan(
        self, repository_id: int, commit_sha: str, trigger: str, version: str, now: datetime
    ) -> ScanRecord: ...

    async def get_scan(self, scan_id: int) -> ScanRecord | None: ...

    async def queued_count(self) -> int: ...

    async def claim_next_scan(self, now: datetime) -> ScanRecord | None: ...

    async def requeue_stale(self, now: datetime, started_before: datetime) -> int: ...

    async def fail_scan(
        self,
        scan_id: int,
        outcome: str,
        now: datetime,
        reset_at: datetime | None = None,
        notices: list[dict[str, Any]] | None = None,
    ) -> None: ...

    async def complete_scan(
        self,
        scan: ScanRecord,
        collected: CollectedDependencies,
        findings: list[DetectedFinding],
        now: datetime,
    ) -> None: ...

    async def snapshot(self, scan_id: int) -> ScanSnapshot: ...
