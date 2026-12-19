"""Read side for the API (AP-4.1): lists, details, reports. Plain dicts, no domain logic."""

import base64
from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import Select, and_, delete, func, select
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.postgres.tables import (
    audit_events,
    components,
    findings,
    occurrences,
    rate_limits,
    repositories,
    scans,
)

MAX_LIMIT = 100


def encode_cursor(offset: int) -> str:
    return base64.urlsafe_b64encode(f"o:{offset}".encode()).decode().rstrip("=")


def decode_cursor(cursor: str | None) -> int:
    if not cursor:
        return 0
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        kind, _, value = raw.partition(":")
        offset = int(value)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError("invalid cursor") from exc
    if kind != "o" or offset < 0:
        raise ValueError("invalid cursor")
    return offset


def _scan_findings(scan_id: int) -> Any:
    """One row per finding of the scan: its most urgent occurrence."""
    return (
        select(
            occurrences.c.finding_id.label("id"),
            occurrences.c.priority,
            occurrences.c.reasons,
            occurrences.c.fixed_version,
            occurrences.c.fix_available,
            components.c.ecosystem,
            components.c.name.label("package_name"),
            components.c.version,
            components.c.purl,
            components.c.is_direct,
            components.c.scope,
            components.c.path,
            components.c.other_paths_count,
            components.c.lockfile_path,
            findings.c.group_key,
            findings.c.aliases,
            findings.c.summary,
            findings.c.severity,
            findings.c.severity_source,
            findings.c.cvss_score,
            findings.c.state,
        )
        .ext(distinct_on(occurrences.c.finding_id))
        .join(components, components.c.id == occurrences.c.component_id)
        .join(findings, findings.c.id == occurrences.c.finding_id)
        .where(occurrences.c.scan_id == scan_id)
        .order_by(
            occurrences.c.finding_id,
            occurrences.c.priority,
            components.c.is_direct.desc(),
            components.c.id,
        )
        .subquery()
    )


def _finding_row(m: Any) -> dict[str, Any]:
    score = m["cvss_score"]
    source = m["severity_source"] or {}
    return {
        "id": m["id"],
        "package": {
            "ecosystem": m["ecosystem"],
            "name": m["package_name"],
            "version": m["version"],
            "purl": m["purl"],
        },
        "lockfile": m["lockfile_path"],
        "direct": m["is_direct"],
        "scope": m["scope"],
        "path": list(m["path"]),
        "other_paths": m["other_paths_count"],
        "advisory": {"display_id": m["group_key"], "ids": list(m["aliases"])},
        "summary": m["summary"],
        "severity": {
            "level": m["severity"],
            "score": float(score) if score is not None else None,
            "method": source.get("method"),
            "source": source.get("advisory_id"),
        },
        "fixed_version": m["fixed_version"],
        "fix_available": m["fix_available"],
        "priority": m["priority"],
        "reasons": list(m["reasons"]),
        "state": m["state"],
    }


class PostgresReadModel:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def scan_summary(self, scan_id: int) -> dict[str, Any] | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    select(*scans.c, repositories.c.owner, repositories.c.name)
                    .join(repositories, repositories.c.id == scans.c.repository_id)
                    .where(scans.c.id == scan_id)
                )
            ).first()
            if row is None:
                return None
            packages = await conn.scalar(
                select(func.count(func.distinct(components.c.purl))).where(
                    components.c.scan_id == scan_id
                )
            )
            sub = _scan_findings(scan_id)
            counts = (
                await conn.execute(select(sub.c.priority, func.count()).group_by(sub.c.priority))
            ).all()
        m = row._mapping
        by_priority = {f"P{p}": 0 for p in range(1, 5)}
        by_priority.update({f"P{p}": n for p, n in counts})
        return {
            "id": m["id"],
            "repository": {"owner": m["owner"], "name": m["name"]},
            "commit_sha": m["commit_sha"],
            "trigger": m["trigger"],
            "status": m["status"],
            "outcome": m["outcome"],
            "created_at": m["created_at"],
            "started_at": m["started_at"],
            "finished_at": m["finished_at"],
            "rate_limit_reset_at": m["reset_at"],
            "notices": list(m["notices"]),
            "lockfiles": list(m["lockfiles"]),
            "unsupported": list(m["unsupported"]),
            "package_count": int(packages or 0),
            "findings_by_priority": by_priority,
            "gitv_version": m["gitv_version"],
        }

    async def scan_findings(
        self,
        scan_id: int,
        *,
        priority: list[int] | None = None,
        severity: list[str] | None = None,
        scope: str | None = None,
        direct: bool | None = None,
        state: list[str] | None = None,
        sort: str = "priority",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], bool]:
        sub = _scan_findings(scan_id)
        query: Select[Any] = select(sub)
        conditions = []
        if priority:
            conditions.append(sub.c.priority.in_(priority))
        if severity:
            conditions.append(sub.c.severity.in_(severity))
        if scope:
            conditions.append(sub.c.scope == scope)
        if direct is not None:
            conditions.append(sub.c.is_direct == direct)
        if state:
            conditions.append(sub.c.state.in_(state))
        if conditions:
            query = query.where(and_(*conditions))
        if sort == "package":
            query = query.order_by(sub.c.package_name, sub.c.priority, sub.c.id)
        else:  # FR-PR-06
            query = query.order_by(
                sub.c.priority, sub.c.cvss_score.desc().nulls_last(), sub.c.package_name, sub.c.id
            )
        query = query.offset(offset).limit(limit + 1)
        async with self._engine.connect() as conn:
            rows = (await conn.execute(query)).mappings().all()
        return [_finding_row(r) for r in rows[:limit]], len(rows) > limit

    async def scan_components(
        self, scan_id: int, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], bool]:
        async with self._engine.connect() as conn:
            rows = (
                (
                    await conn.execute(
                        select(components)
                        .where(components.c.scan_id == scan_id)
                        .order_by(components.c.lockfile_path, components.c.name, components.c.id)
                        .offset(offset)
                        .limit(limit + 1)
                    )
                )
                .mappings()
                .all()
            )
        items = [
            {
                "ecosystem": r["ecosystem"],
                "name": r["name"],
                "version": r["version"],
                "purl": r["purl"],
                "lockfile": r["lockfile_path"],
                "direct": r["is_direct"],
                "scope": r["scope"],
                "optional": r["optional"],
                "unparsable": r["unparsable"],
                "path": list(r["path"]),
                "other_paths": r["other_paths_count"],
            }
            for r in rows[:limit]
        ]
        return items, len(rows) > limit

    async def repository_overview(self, owner: str, name: str) -> dict[str, Any] | None:
        async with self._engine.connect() as conn:
            repo = (
                await conn.execute(
                    select(repositories).where(
                        func.lower(repositories.c.owner) == owner.lower(),
                        func.lower(repositories.c.name) == name.lower(),
                    )
                )
            ).first()
            if repo is None:
                return None
            recent = (
                (
                    await conn.execute(
                        select(scans)
                        .where(scans.c.repository_id == repo.id)
                        .order_by(scans.c.created_at.desc(), scans.c.id.desc())
                        .limit(10)
                    )
                )
                .mappings()
                .all()
            )
        latest = next((s for s in recent if s["outcome"] == "completed"), None)
        open_by_priority: dict[str, int] = {f"P{p}": 0 for p in range(1, 5)}
        if latest is not None:
            items, _ = await self.scan_findings(latest["id"], limit=10_000)
            counted = Counter(f"P{f['priority']}" for f in items if f["state"] == "open")
            open_by_priority.update(counted)
        return {
            "owner": repo.owner,
            "name": repo.name,
            "default_branch": repo.default_branch,
            "latest_completed_scan_id": latest["id"] if latest else None,
            "open_findings_by_priority": open_by_priority,
            "scans": [
                {
                    "id": s["id"],
                    "commit_sha": s["commit_sha"],
                    "status": s["status"],
                    "outcome": s["outcome"],
                    "created_at": s["created_at"],
                    "finished_at": s["finished_at"],
                }
                for s in recent
            ],
        }

    async def finding_detail(self, finding_id: int) -> dict[str, Any] | None:
        async with self._engine.connect() as conn:
            finding = (
                await conn.execute(
                    select(findings, repositories.c.owner, repositories.c.name.label("repo_name"))
                    .join(repositories, repositories.c.id == findings.c.repository_id)
                    .where(findings.c.id == finding_id)
                )
            ).first()
            if finding is None:
                return None
            f = finding._mapping
            rows = (
                (
                    await conn.execute(
                        select(occurrences, components)
                        .join(components, components.c.id == occurrences.c.component_id)
                        .where(
                            occurrences.c.finding_id == finding_id,
                            occurrences.c.scan_id == f["last_seen_scan"],
                        )
                        .order_by(occurrences.c.priority, components.c.id)
                    )
                )
                .mappings()
                .all()
            )
            # All findings of the same package versions in this scan: the input of the plan
            # (FR-RW-03 needs every finding of the package, not only this one).
            component_ids = [r["component_id"] for r in rows]
            package_rows = (
                await conn.execute(
                    select(
                        occurrences.c.component_id,
                        findings.c.group_key,
                        occurrences.c.fixed_version,
                    )
                    .join(findings, findings.c.id == occurrences.c.finding_id)
                    .where(
                        occurrences.c.scan_id == f["last_seen_scan"],
                        occurrences.c.component_id.in_(component_ids),
                    )
                    .order_by(occurrences.c.priority, findings.c.group_key)
                )
            ).all()
            history = (
                (
                    await conn.execute(
                        select(audit_events)
                        .where(audit_events.c.finding_id == finding_id)
                        .order_by(audit_events.c.id)
                    )
                )
                .mappings()
                .all()
            )
        source = f["severity_source"] or {}
        score = f["cvss_score"]
        return {
            "id": f["id"],
            "repository": {"owner": f["owner"], "name": f["repo_name"]},
            "ecosystem": f["ecosystem"],
            "package_name": f["package_name"],
            "advisory": {"display_id": f["group_key"], "ids": list(f["aliases"])},
            "summary": f["summary"],
            "severity": {
                "level": f["severity"],
                "score": float(score) if score is not None else None,
                "method": source.get("method"),
                "source": source.get("advisory_id"),
            },
            "priority": f["priority"],
            "state": f["state"],
            "first_seen_scan": f["first_seen_scan"],
            "last_seen_scan": f["last_seen_scan"],
            "occurrences": [
                {
                    "version": r["version"],
                    "purl": r["purl"],
                    "lockfile": r["lockfile_path"],
                    "direct": r["is_direct"],
                    "scope": r["scope"],
                    "path": list(r["path"]),
                    "other_paths": r["other_paths_count"],
                    "fixed_version": r["fixed_version"],
                    "fix_available": r["fix_available"],
                    "priority": r["priority"],
                    "reasons": list(r["reasons"]),
                    "package_name": r["name"],
                    "package_findings": [
                        {"display_id": p.group_key, "fixed_version": p.fixed_version}
                        for p in package_rows
                        if p.component_id == r["component_id"]
                    ],
                }
                for r in rows
            ],
            "history": [
                {
                    "at": h["at"],
                    "actor": h["actor"],
                    "type": h["type"],
                    "old_value": h["old_value"],
                    "new_value": h["new_value"],
                    "reason": h["reason"],
                    "refs": h["refs"],
                }
                for h in history
            ],
        }

    async def audit_trail(self) -> list[dict[str, Any]]:
        """The whole audit trail in chain order, for the chain check (SEC-09)."""
        async with self._engine.connect() as conn:
            rows = (
                (await conn.execute(select(audit_events).order_by(audit_events.c.id)))
                .mappings()
                .all()
            )
        return [dict(r) for r in rows]

    async def ready(self) -> bool:
        async with self._engine.connect() as conn:
            return await conn.scalar(select(1)) == 1


RATE_LIMIT_RETENTION = timedelta(hours=48)


class PostgresRateLimiter:
    """Fixed-window counters in `rate_limits` that survive a restart.

    Keys hold only a hash of the address; counters older than 48 hours are deleted on the
    next hit (OP-14), so no address hash is kept longer than that.
    """

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def hit(self, key: str, window_start: datetime) -> int:
        base = insert(rate_limits).values(key=key, window_start=window_start, count=1)
        statement = base.on_conflict_do_update(
            index_elements=[rate_limits.c.key, rate_limits.c.window_start],
            set_={"count": rate_limits.c.count + 1},
        ).returning(rate_limits.c.count)
        async with self._engine.begin() as conn:
            await conn.execute(
                delete(rate_limits).where(
                    rate_limits.c.window_start < window_start - RATE_LIMIT_RETENTION
                )
            )
            return int(await conn.scalar(statement) or 0)
