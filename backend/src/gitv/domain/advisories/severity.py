"""Severity of an advisory and of a group (FR-VI-05)."""

from collections.abc import Iterable
from dataclasses import dataclass

from cvss import CVSS3, CVSS4
from cvss.exceptions import CVSSError

from gitv.domain.advisories.models import Advisory, SeverityLevel

_DATABASE_LEVELS = {
    "CRITICAL": SeverityLevel.CRITICAL,
    "HIGH": SeverityLevel.HIGH,
    "MODERATE": SeverityLevel.MEDIUM,
    "MEDIUM": SeverityLevel.MEDIUM,
    "LOW": SeverityLevel.LOW,
}


@dataclass(frozen=True, slots=True)
class Severity:
    level: SeverityLevel
    score: float | None
    method: str  # "CVSS 4.0", "CVSS 3.1", "CVSS 3.0", "source", "none"
    advisory_id: str | None = None

    def describe(self) -> str:
        """For example: "High (CVSS 7.5, source GHSA-35jh-r3h4-6jhm)"."""
        name = self.level.value.capitalize()
        if self.score is not None:
            return f"{name} ({self.method} {self.score:.1f}, source {self.advisory_id})"
        if self.method == "source":
            return f"{name} (rating of the source {self.advisory_id})"
        return name


def level_for_score(score: float) -> SeverityLevel:
    if score >= 9.0:
        return SeverityLevel.CRITICAL
    if score >= 7.0:
        return SeverityLevel.HIGH
    if score >= 4.0:
        return SeverityLevel.MEDIUM
    if score > 0.0:
        return SeverityLevel.LOW
    return SeverityLevel.UNKNOWN


def _score(kind: str, vector: str) -> tuple[float, str] | None:
    try:
        if kind == "CVSS_V4":
            return float(CVSS4(vector).base_score), "CVSS 4.0"
        if kind == "CVSS_V3":
            version = "CVSS 3.0" if vector.startswith("CVSS:3.0/") else "CVSS 3.1"
            return float(CVSS3(vector).base_score), version
    except (CVSSError, ValueError, KeyError):
        return None
    return None


def assess(advisory: Advisory) -> Severity:
    """CVSS vector (4.0 before 3.x), else the source's rating, else Unknown."""
    by_kind = dict(advisory.severity_vectors)
    for kind in ("CVSS_V4", "CVSS_V3"):
        if kind in by_kind and (scored := _score(kind, by_kind[kind])) is not None:
            score, method = scored
            return Severity(level_for_score(score), score, method, advisory.id)
    if advisory.database_severity:
        level = _DATABASE_LEVELS.get(advisory.database_severity.upper())
        if level is not None:
            return Severity(level, None, "source", advisory.id)
    return Severity(SeverityLevel.UNKNOWN, None, "none", advisory.id)


def highest(severities: Iterable[Severity]) -> Severity:
    """The highest level wins; at equal level the higher score (FR-VI-05)."""
    return max(
        severities,
        key=lambda s: (s.level.rank, s.score if s.score is not None else -1.0),
        default=Severity(SeverityLevel.UNKNOWN, None, "none"),
    )
