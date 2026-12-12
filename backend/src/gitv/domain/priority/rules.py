"""Explainable priority (FR-PR-01 to FR-PR-08, ADR-0007).

A small rule table instead of an opaque score: every rule adds one reason line,
always in the same order (FR-PR-05). Reasons are keys with parameters, not sentences;
the user interface turns them into text.
"""

from dataclasses import dataclass, field
from typing import Any

from gitv.domain.advisories.models import SeverityLevel
from gitv.domain.advisories.severity import Severity
from gitv.domain.dependencies.models import Scope

BASE = {
    SeverityLevel.CRITICAL: 1,
    SeverityLevel.HIGH: 2,
    SeverityLevel.MEDIUM: 3,
    SeverityLevel.LOW: 4,
    SeverityLevel.UNKNOWN: 3,
}
DUE_DAYS = {1: 7, 2: 30, 3: 90}  # P4: next regular update (FR-PR-08, own definition)


@dataclass(frozen=True, slots=True)
class Reason:
    key: str  # severity, dependency, scope, fix
    delta: int
    params: dict[str, Any] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        return {"key": self.key, "delta": self.delta, "params": self.params}


@dataclass(frozen=True, slots=True)
class Priority:
    value: int  # 1..4, shown as P1..P4
    reasons: tuple[Reason, ...]

    @property
    def label(self) -> str:
        return f"P{self.value}"

    @property
    def due_days(self) -> int | None:
        return DUE_DAYS.get(self.value)


def prioritize(
    severity: Severity, direct: bool, scope: Scope, fixed_version: str | None
) -> Priority:
    base = BASE[severity.level]
    raise_ = -1 if direct and scope is Scope.PROD and fixed_version is not None else 0  # FR-PR-02
    lower = 1 if scope is Scope.DEV else 0  # FR-PR-03
    reasons = (
        Reason(
            "severity",
            0,
            {
                "level": severity.level.value,
                "score": severity.score,
                "method": severity.method,
                "source": severity.advisory_id,
                "base": base,
            },
        ),
        Reason("dependency", raise_, {"direct": direct}),
        Reason("scope", lower, {"scope": scope.value}),
        Reason("fix", 0, {"available": fixed_version is not None, "version": fixed_version}),
    )
    value = min(max(base + raise_ + lower, 1), 4)  # FR-PR-04
    return Priority(value=value, reasons=reasons)


def sort_key(priority: int, cvss_score: float | None, package_name: str) -> tuple[int, float, str]:
    """FR-PR-06: priority, then CVSS descending (missing last), then package name."""
    return (priority, -(cvss_score if cvss_score is not None else -1.0), package_name)
