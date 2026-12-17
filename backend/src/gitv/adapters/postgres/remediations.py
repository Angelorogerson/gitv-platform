"""Remediation attempts in PostgreSQL (AP-6.4, AP-6.5, 10 ``remediations``)."""

from dataclasses import dataclass, fields
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, exists, insert, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.postgres.store import append_audit
from gitv.adapters.postgres.tables import occurrences, remediations, repositories, scans
from gitv.domain.errors import GitvError

FINISHED_STEPS = frozenset({"fixed", "failed", "closed"})


class RemediationActiveError(GitvError):
    code = "remediation_active"
    status = 409


@dataclass(frozen=True, slots=True)
class RemediationRecord:
    id: int
    finding_id: int
    repository_id: int
    user_id: int
    action: str
    ecosystem: str
    package: str
    installed_version: str
    target_version: str
    major_update: bool
    lockfile: str
    base_branch: str
    branch: str
    step: str
    validation: str | None
    failure_code: str | None
    failure_detail: str | None
    failure_url: str | None
    workflow_run_id: int | None
    workflow_run_url: str | None
    pr_title: str
    pr_body: str
    pr_number: int | None
    pr_url: str | None
    head_sha: str | None
    checks: list[dict[str, Any]]
    checks_since: datetime | None
    before_scan_id: int
    branch_scan_id: int | None
    after_scan_id: int | None
    created_at: datetime
    refreshed_at: datetime | None
    finished_at: datetime | None

    @property
    def finished(self) -> bool:
        return self.finished_at is not None


_FIELDS = [f.name for f in fields(RemediationRecord)]


@dataclass(frozen=True, slots=True)
class ScanState:
    status: str
    outcome: str | None


class PostgresRemediations:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def default_branch(self, repository_id: int) -> str:
        async with self._engine.connect() as conn:
            value = await conn.scalar(
                select(repositories.c.default_branch).where(repositories.c.id == repository_id)
            )
        return str(value)

    async def create(self, values: dict[str, Any], actor: str) -> RemediationRecord:
        try:
            async with self._engine.begin() as conn:
                row = (
                    await conn.execute(
                        insert(remediations)
                        .values(step="dispatched", checks=[], **values)
                        .returning(*remediations.c)
                    )
                ).one()
                await append_audit(
                    conn,
                    repository_id=values["repository_id"],
                    finding_id=values["finding_id"],
                    at=values["created_at"],
                    actor=actor,
                    type="remediation_started",
                    new_value=values["target_version"],
                    refs={"remediation": int(row.id), "branch": values["branch"]},
                )
        except IntegrityError as exc:
            raise RemediationActiveError(
                "This finding already has a remediation in progress"
            ) from exc
        return RemediationRecord(**{name: row._mapping[name] for name in _FIELDS})

    async def get(self, remediation_id: int) -> RemediationRecord | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(select(remediations).where(remediations.c.id == remediation_id))
            ).first()
        return None if row is None else RemediationRecord(**{n: row._mapping[n] for n in _FIELDS})

    async def latest_for_finding(self, finding_id: int) -> RemediationRecord | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    select(remediations)
                    .where(remediations.c.finding_id == finding_id)
                    .order_by(remediations.c.id.desc())
                    .limit(1)
                )
            ).first()
        return None if row is None else RemediationRecord(**{n: row._mapping[n] for n in _FIELDS})

    async def claim_refresh(self, remediation_id: int, now: datetime, interval: timedelta) -> bool:
        """FR-CV-02: at most one refresh per interval; atomic, so parallel clicks count once."""
        async with self._engine.begin() as conn:
            result = await conn.execute(
                update(remediations)
                .where(
                    remediations.c.id == remediation_id,
                    or_(
                        remediations.c.refreshed_at.is_(None),
                        remediations.c.refreshed_at <= now - interval,
                    ),
                )
                .values(refreshed_at=now)
            )
        return result.rowcount == 1

    async def update(
        self, record: RemediationRecord, actor: str, now: datetime, **values: Any
    ) -> RemediationRecord:
        """Save changed fields; a change of ``step`` is also written to the audit trail."""
        new_step = values.get("step")
        if new_step in FINISHED_STEPS:
            values.setdefault("finished_at", now)
        async with self._engine.begin() as conn:
            await conn.execute(
                update(remediations).where(remediations.c.id == record.id).values(**values)
            )
            if new_step is not None and new_step != record.step:
                refs: dict[str, Any] = {"remediation": record.id}
                for key in ("failure_code", "failure_url", "pr_number", "workflow_run_url"):
                    if values.get(key) is not None:
                        refs[key] = values[key]
                await append_audit(
                    conn,
                    repository_id=record.repository_id,
                    finding_id=record.finding_id,
                    at=now,
                    actor=actor,
                    type="remediation_step",
                    old_value=record.step,
                    new_value=new_step,
                    reason=values.get("failure_detail"),
                    refs=refs,
                )
        updated = await self.get(record.id)
        if updated is None:
            raise RuntimeError(f"remediation {record.id} disappeared")
        return updated

    async def scan_state(self, scan_id: int) -> ScanState:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    select(scans.c.status, scans.c.outcome).where(scans.c.id == scan_id)
                )
            ).one()
        return ScanState(str(row.status), row.outcome)

    async def scan_has_finding(self, scan_id: int, finding_id: int) -> bool:
        async with self._engine.connect() as conn:
            found = await conn.scalar(
                select(
                    exists().where(
                        and_(
                            occurrences.c.scan_id == scan_id, occurrences.c.finding_id == finding_id
                        )
                    )
                )
            )
        return bool(found)
