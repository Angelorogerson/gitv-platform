"""PostgreSQL implementation of the Store port (AP-3.1, AP-3.3)."""

from dataclasses import asdict
from datetime import datetime
from typing import Any

from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Row
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from gitv.adapters.postgres.tables import (
    audit_events,
    components,
    findings,
    occurrences,
    remediations,
    repositories,
    risk_decisions,
    scans,
)
from gitv.domain.advisories.models import SeverityLevel
from gitv.domain.audit.chain import event_hash
from gitv.domain.findings.compare import FindingSnapshot
from gitv.domain.findings.detect import DetectedFinding, FindingKey
from gitv.domain.remediation.system_events import KnownFinding, system_events
from gitv.domain.remediation.workflow import State, Transition
from gitv.ports.repository_host import RepositoryInfo
from gitv.ports.store import (
    COMPLETED,
    FINISHED,
    NO_SUPPORTED_MANIFESTS,
    QUEUED,
    REUSABLE_OUTCOMES,
    RUNNING,
    ScanRecord,
    ScanSnapshot,
)
from gitv.services.collect import CollectedDependencies

AUDIT_LOCK = 4_711_042  # pg_advisory_xact_lock key that serializes the hash chain
SYSTEM = "system"
# Scans of a remediation branch (Phase 6) do not change states of the default branch.
BRANCH_TRIGGER = "verification"


def _scan_columns() -> list[Any]:
    return [*scans.c, repositories.c.owner, repositories.c.name]


def _scan(row: Row[Any]) -> ScanRecord:
    m = row._mapping
    return ScanRecord(
        id=m["id"],
        repository_id=m["repository_id"],
        owner=m["owner"],
        name=m["name"],
        commit_sha=m["commit_sha"],
        trigger=m["trigger"],
        status=m["status"],
        outcome=m["outcome"],
        created_at=m["created_at"],
        started_at=m["started_at"],
        finished_at=m["finished_at"],
        attempts=m["attempts"],
        gitv_version=m["gitv_version"],
        reset_at=m["reset_at"],
        notices=list(m["notices"]),
        lockfiles=list(m["lockfiles"]),
        unsupported=list(m["unsupported"]),
    )


async def append_audit(conn: AsyncConnection, **event: Any) -> None:
    """Append one event to the hash chain (FR-RA-01 to FR-RA-03)."""
    await conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": AUDIT_LOCK})
    previous = await conn.scalar(select(audit_events.c.hash).order_by(audit_events.c.id.desc()))
    event.setdefault("refs", {})
    event["prev_hash"] = previous
    event["hash"] = event_hash(event, previous)
    await conn.execute(audit_events.insert().values(**event))


class PostgresStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def upsert_repository(self, info: RepositoryInfo) -> int:
        async with self._engine.begin() as conn:
            existing = await conn.scalar(
                select(repositories.c.id).where(
                    func.lower(repositories.c.owner) == info.ref.owner.lower(),
                    func.lower(repositories.c.name) == info.ref.name.lower(),
                )
            )
            if existing is not None:
                await conn.execute(
                    update(repositories)
                    .where(repositories.c.id == existing)
                    .values(
                        owner=info.ref.owner, name=info.ref.name, default_branch=info.default_branch
                    )
                )
                return int(existing)
            new_id = await conn.scalar(
                insert(repositories)
                .values(
                    owner=info.ref.owner, name=info.ref.name, default_branch=info.default_branch
                )
                .returning(repositories.c.id)
            )
            return int(new_id)

    def _select_scans(self) -> Any:
        return select(*_scan_columns()).join(
            repositories, repositories.c.id == scans.c.repository_id
        )

    async def find_reusable_scan(
        self, repository_id: int, commit_sha: str, trigger: str
    ) -> ScanRecord | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    self._select_scans().where(
                        scans.c.repository_id == repository_id,
                        scans.c.commit_sha == commit_sha,
                        scans.c.trigger == trigger,
                        or_(scans.c.outcome.is_(None), scans.c.outcome.in_(REUSABLE_OUTCOMES)),
                    )
                )
            ).first()
        return _scan(row) if row else None

    async def create_scan(
        self, repository_id: int, commit_sha: str, trigger: str, version: str, now: datetime
    ) -> ScanRecord:
        async with self._engine.begin() as conn:
            scan_id = await conn.scalar(
                insert(scans)
                .values(
                    repository_id=repository_id,
                    commit_sha=commit_sha,
                    trigger=trigger,
                    status=QUEUED,
                    created_at=now,
                    notices=[],
                    lockfiles=[],
                    unsupported=[],
                    attempts=0,
                    gitv_version=version,
                )
                .returning(scans.c.id)
            )
        scan = await self.get_scan(int(scan_id))
        if scan is None:
            raise RuntimeError("scan vanished after insert")
        return scan

    async def get_scan(self, scan_id: int) -> ScanRecord | None:
        async with self._engine.connect() as conn:
            row = (await conn.execute(self._select_scans().where(scans.c.id == scan_id))).first()
        return _scan(row) if row else None

    async def queued_count(self) -> int:
        async with self._engine.connect() as conn:
            count = await conn.scalar(
                select(func.count()).select_from(scans).where(scans.c.status != FINISHED)
            )
        return int(count or 0)

    async def claim_next_scan(self, now: datetime) -> ScanRecord | None:
        """FOR UPDATE SKIP LOCKED: two workers never take the same scan (AP-3.3)."""
        next_id = (
            select(scans.c.id)
            .where(scans.c.status == QUEUED)
            .order_by(scans.c.created_at, scans.c.id)
            .limit(1)
            .with_for_update(skip_locked=True)
            .scalar_subquery()
        )
        async with self._engine.begin() as conn:
            claimed = await conn.scalar(
                update(scans)
                .where(scans.c.id == next_id)
                .values(status=RUNNING, started_at=now, attempts=scans.c.attempts + 1)
                .returning(scans.c.id)
            )
        return await self.get_scan(int(claimed)) if claimed is not None else None

    async def requeue_stale(self, now: datetime, started_before: datetime) -> int:
        stale = and_(scans.c.status == RUNNING, scans.c.started_at < started_before)
        async with self._engine.begin() as conn:
            given_up = await conn.execute(
                update(scans)
                .where(stale, scans.c.attempts >= 3)
                .values(status=FINISHED, outcome="internal_error", finished_at=now)
            )
            requeued = await conn.execute(update(scans).where(stale).values(status=QUEUED))
        return int(requeued.rowcount + given_up.rowcount)

    async def fail_scan(
        self,
        scan_id: int,
        outcome: str,
        now: datetime,
        reset_at: datetime | None = None,
        notices: list[dict[str, Any]] | None = None,
    ) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                update(scans)
                .where(scans.c.id == scan_id)
                .values(
                    status=FINISHED,
                    outcome=outcome,
                    finished_at=now,
                    reset_at=reset_at,
                    notices=notices or [],
                )
            )

    async def complete_scan(
        self,
        scan: ScanRecord,
        collected: CollectedDependencies,
        detected: list[DetectedFinding],
        now: datetime,
    ) -> None:
        outcome = NO_SUPPORTED_MANIFESTS if collected.no_supported_manifests else COMPLETED
        async with self._engine.begin() as conn:
            component_ids: dict[int, int] = {}
            for occurrence in collected.occurrences:
                c = occurrence.component
                component_ids[id(occurrence)] = int(
                    await conn.scalar(
                        insert(components)
                        .values(
                            scan_id=scan.id,
                            ecosystem=c.ecosystem.value,
                            name=c.name,
                            version=c.version,
                            purl=c.purl,
                            lockfile_path=occurrence.lockfile,
                            is_direct=occurrence.direct,
                            scope=occurrence.scope.value,
                            optional=occurrence.optional,
                            unparsable=not c.parsable,
                            path=list(occurrence.path),
                            other_paths_count=occurrence.other_paths,
                        )
                        .returning(components.c.id)
                    )
                )
            known = await self._known_findings(conn, scan.repository_id)
            previous = await self._previous_completed_scan(conn, scan)
            seen: dict[int, SeverityLevel] = {}
            for finding in detected:
                finding_id = await self._save_finding(conn, scan, finding, component_ids)
                seen[finding_id] = finding.severity.level
            if outcome == COMPLETED and scan.trigger != BRANCH_TRIGGER:
                verifying = set(
                    (
                        await conn.execute(
                            select(remediations.c.finding_id).where(
                                remediations.c.repository_id == scan.repository_id,
                                remediations.c.finished_at.is_(None),
                            )
                        )
                    ).scalars()
                )
                changes = system_events(known, seen, previous, now.date(), verifying)
                for finding_id, change in changes:
                    await self._apply_system_change(conn, scan, finding_id, change, now)
            await conn.execute(
                update(scans)
                .where(scans.c.id == scan.id)
                .values(
                    status=FINISHED,
                    outcome=outcome,
                    finished_at=now,
                    notices=[asdict(n) for n in collected.notices],
                    lockfiles=collected.lockfiles,
                    unsupported=collected.unsupported,
                )
            )
            await append_audit(
                conn,
                repository_id=scan.repository_id,
                finding_id=None,
                at=now,
                actor=SYSTEM,
                type="scan_finished",
                old_value=None,
                new_value=outcome,
                reason=None,
                refs={"scan_id": scan.id, "commit": scan.commit_sha, "findings": len(detected)},
            )

    @staticmethod
    async def _known_findings(conn: AsyncConnection, repository_id: int) -> list[KnownFinding]:
        latest_risk = (
            select(risk_decisions.c.finding_id, func.max(risk_decisions.c.id).label("id"))
            .where(risk_decisions.c.kind == "accepted_risk")
            .group_by(risk_decisions.c.finding_id)
            .subquery()
        )
        rows = await conn.execute(
            select(
                findings.c.id,
                findings.c.state,
                findings.c.severity,
                findings.c.last_seen_scan,
                risk_decisions.c.expires_on,
            )
            .outerjoin(latest_risk, latest_risk.c.finding_id == findings.c.id)
            .outerjoin(risk_decisions, risk_decisions.c.id == latest_risk.c.id)
            .where(findings.c.repository_id == repository_id)
        )
        return [
            KnownFinding(
                id=int(r.id),
                state=State(r.state),
                severity=SeverityLevel(r.severity),
                last_seen_scan=int(r.last_seen_scan),
                risk_expires_on=r.expires_on,
            )
            for r in rows
        ]

    @staticmethod
    async def _previous_completed_scan(conn: AsyncConnection, scan: ScanRecord) -> int | None:
        previous = await conn.scalar(
            select(func.max(scans.c.id)).where(
                scans.c.repository_id == scan.repository_id,
                scans.c.id != scan.id,
                scans.c.outcome == COMPLETED,
                scans.c.trigger != BRANCH_TRIGGER,
            )
        )
        return None if previous is None else int(previous)

    @staticmethod
    async def _apply_system_change(
        conn: AsyncConnection, scan: ScanRecord, finding_id: int, change: Transition, now: datetime
    ) -> None:
        """FR-RW-02 rows with trigger "System" after a default-branch scan (FA-23)."""
        await conn.execute(
            update(findings).where(findings.c.id == finding_id).values(state=change.new_state.value)
        )
        data = dict(change.data)
        await append_audit(
            conn,
            repository_id=scan.repository_id,
            finding_id=finding_id,
            at=now,
            actor=SYSTEM,
            type="state_changed",
            old_value=change.old_state.value,
            new_value=change.new_state.value,
            reason=data.pop("note", None),
            refs={"event": change.event.value, "scan_id": scan.id, **data},
        )

    async def _save_finding(
        self,
        conn: AsyncConnection,
        scan: ScanRecord,
        finding: DetectedFinding,
        component_ids: dict[int, int],
    ) -> int:
        key = finding.key
        existing = (
            await conn.execute(
                select(findings.c.id, findings.c.priority).where(
                    findings.c.repository_id == scan.repository_id,
                    findings.c.ecosystem == key.ecosystem,
                    findings.c.package_name == key.package_name,
                    findings.c.group_key == key.group_key,
                )
            )
        ).first()
        severity = finding.severity
        values = {
            "aliases": list(finding.ids),
            "summary": finding.summary,
            "severity": severity.level.value,
            "severity_source": {"method": severity.method, "advisory_id": severity.advisory_id},
            "cvss_score": severity.score,
            "priority": finding.priority,
            "last_seen_scan": scan.id,
        }
        refs = {"scan_id": scan.id, "commit": scan.commit_sha}
        if existing is None:
            finding_id = int(
                await conn.scalar(
                    insert(findings)
                    .values(
                        repository_id=scan.repository_id,
                        ecosystem=key.ecosystem,
                        package_name=key.package_name,
                        group_key=key.group_key,
                        state="open",
                        first_seen_scan=scan.id,
                        **values,
                    )
                    .returning(findings.c.id)
                )
            )
            await append_audit(
                conn,
                repository_id=scan.repository_id,
                finding_id=finding_id,
                at=scan.started_at or scan.created_at,
                actor=SYSTEM,
                type="finding_detected",
                old_value=None,
                new_value=f"P{finding.priority}",
                reason=None,
                refs=refs,
            )
        else:
            finding_id = int(existing.id)
            await conn.execute(update(findings).where(findings.c.id == finding_id).values(**values))
            if existing.priority != finding.priority:  # FR-PR-07
                await append_audit(
                    conn,
                    repository_id=scan.repository_id,
                    finding_id=finding_id,
                    at=scan.started_at or scan.created_at,
                    actor=SYSTEM,
                    type="priority_changed",
                    old_value=f"P{existing.priority}",
                    new_value=f"P{finding.priority}",
                    reason=None,
                    refs=refs,
                )
        for detected in finding.occurrences:
            await conn.execute(
                insert(occurrences).values(
                    finding_id=finding_id,
                    scan_id=scan.id,
                    component_id=component_ids[id(detected.occurrence)],
                    fixed_version=detected.fixed_version,
                    fix_available=detected.fixed_version is not None,
                    priority=detected.priority.value,
                    reasons=[r.as_json() for r in detected.priority.reasons],
                )
            )
        return finding_id

    async def snapshot(self, scan_id: int) -> ScanSnapshot:
        async with self._engine.connect() as conn:
            rows = await conn.execute(
                select(
                    findings.c.ecosystem,
                    findings.c.package_name,
                    findings.c.group_key,
                    findings.c.aliases,
                )
                .distinct()
                .join(occurrences, occurrences.c.finding_id == findings.c.id)
                .where(occurrences.c.scan_id == scan_id)
            )
            snapshots = [
                FindingSnapshot(
                    FindingKey(r.ecosystem, r.package_name, r.group_key), frozenset(r.aliases)
                )
                for r in rows
            ]
            packages = await conn.execute(
                select(components.c.ecosystem, components.c.name, components.c.version)
                .distinct()
                .where(components.c.scan_id == scan_id)
            )
            return ScanSnapshot(
                findings=snapshots, packages=[(p.ecosystem, p.name, p.version) for p in packages]
            )
