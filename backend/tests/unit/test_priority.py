"""FR-PR-01 to FR-PR-08 with the example table from 02."""

import pytest

from gitv.domain.advisories.models import SeverityLevel
from gitv.domain.advisories.severity import Severity
from gitv.domain.dependencies.models import Scope
from gitv.domain.priority.rules import prioritize, sort_key

H, C, M, L, U = (
    SeverityLevel.HIGH,
    SeverityLevel.CRITICAL,
    SeverityLevel.MEDIUM,
    SeverityLevel.LOW,
    SeverityLevel.UNKNOWN,
)


def sev(level: SeverityLevel, score: float | None = None) -> Severity:
    return Severity(level, score, "CVSS 3.1" if score else "none", "GHSA-x")


@pytest.mark.parametrize(
    ("level", "direct", "scope", "fix", "expected"),
    [
        (H, True, Scope.PROD, "4.17.21", 1),  # 2 - 1
        (C, False, Scope.DEV, "1.0.1", 2),  # 1 + 1
        (M, False, Scope.PROD, "1.0.1", 3),  # 3
        (C, True, Scope.PROD, "1.0.1", 1),  # 1 - 1, clamped
        (L, True, Scope.DEV, None, 4),  # 4 + 1, clamped
        (H, True, Scope.PROD, None, 2),  # 2
    ],
    ids=["example-1", "example-2", "example-3", "example-4", "example-5", "example-6"],
)
def test_fr_pr_example_table_from_02(
    level: SeverityLevel, direct: bool, scope: Scope, fix: str | None, expected: int
) -> None:
    assert prioritize(sev(level), direct, scope, fix).value == expected


@pytest.mark.parametrize(("level", "base"), [(C, 1), (H, 2), (M, 3), (L, 4), (U, 3)])
def test_fr_pr_01_base_values(level: SeverityLevel, base: int) -> None:
    priority = prioritize(sev(level), False, Scope.PROD, None)
    assert priority.value == base
    assert priority.reasons[0].params["base"] == base


def test_fr_pr_02_indirect_prod_with_fix_is_not_raised() -> None:
    assert prioritize(sev(H), False, Scope.PROD, "1.0").value == 2


def test_fr_pr_05_reason_order_and_deltas() -> None:
    priority = prioritize(sev(H, 7.5), True, Scope.PROD, "4.17.21")
    assert [r.key for r in priority.reasons] == ["severity", "dependency", "scope", "fix"]
    assert [r.delta for r in priority.reasons] == [0, -1, 0, 0]
    assert priority.reasons[0].params["score"] == 7.5
    assert priority.reasons[3].params == {"available": True, "version": "4.17.21"}
    assert priority.label == "P1"


def test_fr_pr_06_sort_order() -> None:
    rows = [(2, 7.5, "b"), (1, None, "z"), (2, 9.8, "c"), (2, None, "a"), (2, 7.5, "a")]
    rows.sort(key=lambda r: sort_key(*r))
    assert rows == [(1, None, "z"), (2, 9.8, "c"), (2, 7.5, "a"), (2, 7.5, "b"), (2, None, "a")]


@pytest.mark.parametrize(("value", "days"), [(1, 7), (2, 30), (3, 90), (4, None)])
def test_fr_pr_08_due_days(value: int, days: int | None) -> None:
    levels = {1: C, 2: H, 3: M, 4: L}
    assert prioritize(sev(levels[value]), False, Scope.PROD, None).due_days == days
