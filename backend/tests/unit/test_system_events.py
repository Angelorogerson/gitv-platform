"""System transitions after a default-branch scan (FR-RW-02, FA-23, AK-07.4, 07.5, 08.3, 08.4)."""

from datetime import date

import pytest

from gitv.domain.advisories.models import SeverityLevel as Sev
from gitv.domain.remediation.system_events import KnownFinding, system_events
from gitv.domain.remediation.workflow import NOT_CONFIRMED_BY_CI, Event, State

TODAY = date(2026, 12, 12)
PREVIOUS = 10


def _known(state: State, **kw: object) -> KnownFinding:
    values: dict[str, object] = {
        "id": 1,
        "state": state,
        "severity": Sev.HIGH,
        "last_seen_scan": PREVIOUS,
    }
    values.update(kw)
    return KnownFinding(**values)  # type: ignore[arg-type]


def _events(known: KnownFinding, seen: Sev | None) -> list[tuple[Event, State]]:
    result = system_events([known], {} if seen is None else {known.id: seen}, PREVIOUS, TODAY)
    return [(t.event, t.new_state) for _, t in result]


@pytest.mark.parametrize("state", [s for s in State if s is not State.FIXED])
def test_ak_07_5_gone_from_default_branch_is_fixed_not_confirmed(state: State) -> None:
    [(_, change)] = system_events([_known(state)], {}, PREVIOUS, TODAY)
    assert change.new_state is State.FIXED
    assert change.data == {"note": NOT_CONFIRMED_BY_CI}


def test_fixed_and_gone_stays_quiet() -> None:
    assert _events(_known(State.FIXED), None) == []


def test_ak_07_4_fixed_and_seen_again_is_open() -> None:
    assert _events(_known(State.FIXED), Sev.HIGH) == [(Event.REAPPEARED, State.OPEN)]


def test_ak_07_4_false_positive_seen_again_after_missing_is_open() -> None:
    missing_before = _known(State.FALSE_POSITIVE, last_seen_scan=PREVIOUS - 1)
    assert _events(missing_before, Sev.HIGH) == [(Event.REAPPEARED, State.OPEN)]


def test_false_positive_still_reported_stays_false_positive() -> None:
    assert _events(_known(State.FALSE_POSITIVE), Sev.HIGH) == []


def test_ak_08_3_expired_risk_is_open() -> None:
    for expiry in (TODAY, date(2026, 12, 1)):
        known = _known(State.ACCEPTED_RISK, risk_expires_on=expiry)
        assert _events(known, Sev.HIGH) == [(Event.RISK_EXPIRED, State.OPEN)]


def test_risk_before_expiry_stays() -> None:
    known = _known(State.ACCEPTED_RISK, risk_expires_on=date(2026, 12, 13))
    assert _events(known, Sev.HIGH) == []


def test_ak_08_4_raised_severity_reopens_accepted_risk() -> None:
    known = _known(State.ACCEPTED_RISK, severity=Sev.MEDIUM, risk_expires_on=date(2027, 3, 1))
    assert _events(known, Sev.CRITICAL) == [(Event.SEVERITY_RAISED, State.OPEN)]
    assert _events(known, Sev.MEDIUM) == []
    assert _events(known, Sev.LOW) == []


@pytest.mark.parametrize(
    "state",
    [State.OPEN, State.TRIAGED, State.REMEDIATION_PLANNED, State.CHANGE_PROPOSED],
)
def test_seen_findings_in_working_states_are_not_touched(state: State) -> None:
    assert _events(_known(state), Sev.CRITICAL) == []


def test_finding_under_remediation_is_not_shortcut_to_fixed() -> None:
    """FR-CV-05: GitV confirms these itself with evidence; no "not confirmed by CI"."""
    known = _known(State.VALIDATION_RUNNING)
    assert system_events([known], {}, 6, TODAY, verifying={known.id}) == []
    assert system_events([known], {}, 6, TODAY)[0][1].new_state is State.FIXED
