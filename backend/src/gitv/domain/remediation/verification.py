"""Verification of a remediation (FR-CV-02 to FR-CV-05, AP-6.5).

Pure functions: the checks of a commit are assessed, then the three conditions of Fixed are
weighed. Nothing here reads the clock or GitHub; the service passes both in.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

NO_CHECKS_AFTER = timedelta(minutes=10)  # FR-CV-03
REFRESH_INTERVAL = timedelta(seconds=30)  # FR-CV-02

GOOD = frozenset({"success", "neutral", "skipped"})
BAD = frozenset({"failure", "timed_out", "cancelled", "action_required"})


class Validation(StrEnum):
    """FR-CV-03, also the values of ``remediations.validation`` (10)."""

    PENDING = "pending"
    PASSED = "passed"
    FAILED = "failed"
    NO_CHECKS = "no_checks"


@dataclass(frozen=True, slots=True)
class CheckResult:
    """One check run at the head commit of the pull request."""

    name: str
    status: str  # queued, in_progress, completed (and newer values GitHub may add)
    conclusion: str | None
    url: str | None = None

    @property
    def completed(self) -> bool:
        return self.status == "completed"


def assess_checks(
    checks: Sequence[CheckResult], waiting_since: datetime, now: datetime
) -> Validation:
    """FR-CV-03.

    ``failed`` as soon as one check ended badly, even while others still run. ``passed`` only
    when there is at least one check, all are completed and each ended well. Without any check
    after ten minutes: ``no_checks``. Everything else, including an unknown conclusion of a
    completed check, is ``pending``: GitV does not count something it cannot classify as good.
    """
    if any(c.completed and c.conclusion in BAD for c in checks):
        return Validation.FAILED
    if not checks:
        return (
            Validation.NO_CHECKS if now - waiting_since >= NO_CHECKS_AFTER else Validation.PENDING
        )
    if all(c.completed and c.conclusion in GOOD for c in checks):
        return Validation.PASSED
    return Validation.PENDING


def failed_checks(checks: Sequence[CheckResult]) -> tuple[CheckResult, ...]:
    """The checks named in the history when validation fails (FR-CV-04)."""
    return tuple(c for c in checks if c.completed and c.conclusion in BAD)


class Verdict(StrEnum):
    """Where a remediation stands with respect to Fixed (FR-CV-05)."""

    NOT_YET = "not_yet"
    VERIFIED_ON_BRANCH = "verified_on_branch"
    FIXED = "fixed"


@dataclass(frozen=True, slots=True)
class FixedEvidence:
    """What is known about the three conditions of FR-CV-05.

    ``None`` for a scan means: no completed scan yet. ``finding_on_*`` is only meaningful
    when the matching scan exists.
    """

    validation: Validation
    head_sha: str | None = None
    branch_scan_id: int | None = None
    finding_on_branch: bool = True
    merged: bool = False
    default_scan_id: int | None = None
    finding_on_default: bool = True


def verdict(evidence: FixedEvidence) -> Verdict:
    """FR-CV-05: Fixed only if all three conditions hold; the first two alone are
    "verified on branch"."""
    on_branch = (
        evidence.validation is Validation.PASSED
        and evidence.branch_scan_id is not None
        and not evidence.finding_on_branch
    )
    if not on_branch:
        return Verdict.NOT_YET
    confirmed = (
        evidence.merged and evidence.default_scan_id is not None and not evidence.finding_on_default
    )
    return Verdict.FIXED if confirmed else Verdict.VERIFIED_ON_BRANCH


def evidence_lines(evidence: FixedEvidence) -> tuple[str, ...]:
    """The "Nachweise" recorded with the transition to Fixed (FR-RW-02)."""
    return (
        f"checks passed at {evidence.head_sha}",
        f"scan {evidence.branch_scan_id} of the pull request commit no longer contains the finding",
        f"pull request merged; scan {evidence.default_scan_id} of the default branch confirms it",
    )
