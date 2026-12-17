"""FR-CV-03 (assessment of checks) and FR-CV-05 (Fixed), AP-6.5."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gitv.domain.remediation.verification import (
    BAD,
    GOOD,
    NO_CHECKS_AFTER,
    CheckResult,
    FixedEvidence,
    Validation,
    Verdict,
    assess_checks,
    evidence_lines,
    failed_checks,
    verdict,
)

T0 = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)


def done(conclusion: str, name: str = "test") -> CheckResult:
    return CheckResult(name, "completed", conclusion, f"https://github.com/checks/{name}")


def running(name: str = "test") -> CheckResult:
    return CheckResult(name, "in_progress", None)


@pytest.mark.parametrize("conclusion", sorted(GOOD))
def test_fr_cv_03_all_completed_and_good_is_passed(conclusion: str) -> None:
    assert assess_checks([done(conclusion), done("success", "lint")], T0, T0) is Validation.PASSED


@pytest.mark.parametrize("conclusion", sorted(BAD))
def test_fr_cv_03_one_bad_conclusion_is_failed(conclusion: str) -> None:
    assert assess_checks([done("success"), done(conclusion, "e2e")], T0, T0) is Validation.FAILED


def test_fr_cv_03_failed_as_soon_as_one_fails_while_others_still_run() -> None:
    assert assess_checks([running("slow"), done("failure", "unit")], T0, T0) is Validation.FAILED


def test_fr_cv_03_running_check_is_pending() -> None:
    assert assess_checks([done("success"), running("e2e")], T0, T0) is Validation.PENDING


def test_fr_cv_03_queued_check_is_pending() -> None:
    queued = CheckResult("build", "queued", None)
    assert assess_checks([queued], T0, T0 + timedelta(hours=1)) is Validation.PENDING


def test_fr_cv_03_unknown_conclusion_is_not_counted_as_good() -> None:
    assert assess_checks([done("stale")], T0, T0) is Validation.PENDING


def test_fr_cv_03_no_checks_is_pending_for_ten_minutes() -> None:
    assert assess_checks([], T0, T0 + NO_CHECKS_AFTER - timedelta(seconds=1)) is Validation.PENDING


def test_fr_cv_03_no_checks_after_ten_minutes() -> None:
    assert assess_checks([], T0, T0 + NO_CHECKS_AFTER) is Validation.NO_CHECKS


CHECK = st.builds(
    CheckResult,
    name=st.sampled_from(["unit", "lint", "e2e"]),
    status=st.sampled_from(["queued", "in_progress", "completed"]),
    conclusion=st.one_of(st.none(), st.sampled_from(sorted(GOOD | BAD | {"stale"}))),
)


@given(st.lists(CHECK, max_size=6), st.integers(min_value=0, max_value=3600))
def test_fr_cv_03_properties(checks: list[CheckResult], seconds: int) -> None:
    result = assess_checks(checks, T0, T0 + timedelta(seconds=seconds))
    if result is Validation.PASSED:
        assert checks
        assert all(c.completed and c.conclusion in GOOD for c in checks)
    if result is Validation.NO_CHECKS:
        assert not checks
    if any(c.completed and c.conclusion in BAD for c in checks):
        assert result is Validation.FAILED


def test_fr_cv_04_failed_checks_keeps_names_and_links() -> None:
    checks = [done("success", "lint"), done("failure", "unit"), done("timed_out", "e2e")]
    assert [(c.name, c.url) for c in failed_checks(checks)] == [
        ("unit", "https://github.com/checks/unit"),
        ("e2e", "https://github.com/checks/e2e"),
    ]


ALL_GOOD = FixedEvidence(
    validation=Validation.PASSED,
    head_sha="abc123",
    branch_scan_id=11,
    finding_on_branch=False,
    merged=True,
    default_scan_id=12,
    finding_on_default=False,
)


def test_fr_cv_05_all_three_conditions_give_fixed() -> None:
    assert verdict(ALL_GOOD) is Verdict.FIXED


@pytest.mark.parametrize(
    "broken",
    [
        {"validation": Validation.PENDING},
        {"validation": Validation.FAILED},
        {"validation": Validation.NO_CHECKS},
        {"branch_scan_id": None},
        {"finding_on_branch": True},
    ],
    ids=["checks-pending", "checks-failed", "no-checks", "no-branch-scan", "still-on-branch"],
)
def test_fr_cv_05_condition_one_or_two_broken_is_not_fixed(broken: dict[str, object]) -> None:
    assert verdict(replace(ALL_GOOD, **broken)) is Verdict.NOT_YET  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "broken",
    [{"merged": False}, {"default_scan_id": None}, {"finding_on_default": True}],
    ids=["not-merged", "no-default-scan", "still-on-default"],
)
def test_fr_cv_05_condition_three_broken_is_verified_on_branch(broken: dict[str, object]) -> None:
    assert verdict(replace(ALL_GOOD, **broken)) is Verdict.VERIFIED_ON_BRANCH  # type: ignore[arg-type]


def test_fr_cv_05_evidence_names_commit_and_both_scans() -> None:
    lines = evidence_lines(ALL_GOOD)
    assert len(lines) == 3
    assert "abc123" in lines[0]
    assert "scan 11" in lines[1]
    assert "scan 12" in lines[2]
