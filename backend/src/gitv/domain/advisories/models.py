"""Advisory model built from OSV JSON (schema 1.x)."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class SeverityLevel(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"

    @property
    def rank(self) -> int:
        """Higher is more severe; Unknown ranks below Low for the group maximum."""
        return {"critical": 4, "high": 3, "medium": 2, "low": 1, "unknown": 0}[self.value]


@dataclass(frozen=True, slots=True)
class AffectedRange:
    type: str  # SEMVER, ECOSYSTEM, GIT
    events: tuple[tuple[str, str], ...]  # ("introduced", "0"), ("fixed", "4.17.21"), ...


@dataclass(frozen=True, slots=True)
class Affected:
    ecosystem: str
    name: str
    ranges: tuple[AffectedRange, ...]


@dataclass(frozen=True, slots=True)
class Advisory:
    id: str
    aliases: tuple[str, ...]
    summary: str
    modified: str
    withdrawn: str | None
    severity_vectors: tuple[
        tuple[str, str], ...
    ]  # (type, vector), e.g. ("CVSS_V3", "CVSS:3.1/...")
    database_severity: str | None
    affected: tuple[Affected, ...]
    references: tuple[str, ...]
    payload: Mapping[str, Any] = field(default_factory=dict, compare=False, repr=False)


def _str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def advisory_from_osv(data: Mapping[str, Any]) -> Advisory:
    affected: list[Affected] = []
    for item in data.get("affected", []) or []:
        package = item.get("package", {}) or {}
        ranges = tuple(
            AffectedRange(
                type=_str(r.get("type")),
                events=tuple(
                    (str(k), str(v))
                    for event in r.get("events", []) or []
                    for k, v in event.items()
                ),
            )
            for r in item.get("ranges", []) or []
        )
        affected.append(Affected(_str(package.get("ecosystem")), _str(package.get("name")), ranges))
    database = data.get("database_specific") or {}
    return Advisory(
        id=_str(data.get("id")),
        aliases=tuple(str(a) for a in data.get("aliases", []) or []),
        summary=_str(data.get("summary")),
        modified=_str(data.get("modified")),
        withdrawn=data.get("withdrawn") or None,
        severity_vectors=tuple(
            (_str(s.get("type")), _str(s.get("score"))) for s in data.get("severity", []) or []
        ),
        database_severity=database.get("severity") if isinstance(database, dict) else None,
        affected=tuple(affected),
        references=tuple(_str(r.get("url")) for r in data.get("references", []) or []),
        payload=data,
    )
