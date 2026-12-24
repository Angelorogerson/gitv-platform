"""AP-5.1: complete transition matrix of FR-RW-02 (AK-07.1 to AK-07.5, AK-08.1 to AK-08.4).

The expected table is written out here a second time, independent of ``RULES``, so that a
wrong rule in the code cannot make its own test pass.
"""

from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gitv.domain.remediation.workflow import (
    MAX_RISK_DAYS,
    NOT_CONFIRMED_BY_CI,
    USER_EVENT_FOR_TARGET,
    Actor,
    Context,
    Event,
    InvalidTransitionError,
    Measure,
    MissingRequiredFieldError,
    State,
    ValidationFailure,
    transition,
    user_targets,
)

TODAY = date(2026, 12, 14)
S, E, U, SYS = State, Event, Actor.USER, Actor.SYSTEM
ALL = set(State)

# (sources, event, actors, target) — one line per row of the table in 02, section 7.
TABLE: list[tuple[set[State], Event, set[Actor], State]] = [
    ({S.OPEN}, E.TRIAGE, {U}, S.TRIAGED),
    ({S.OPEN, S.TRIAGED}, E.PLAN, {U}, S.REMEDIATION_PLANNED),
    ({S.OPEN, S.TRIAGED, S.REMEDIATION_PLANNED}, E.ACCEPT_RISK, {U}, S.ACCEPTED_RISK),
    ({S.OPEN, S.TRIAGED}, E.MARK_FALSE_POSITIVE, {U}, S.FALSE_POSITIVE),
    ({S.REMEDIATION_PLANNED}, E.LINK_PULL_REQUEST, {U, SYS}, S.CHANGE_PROPOSED),
    ({S.CHANGE_PROPOSED}, E.CHECKS_STARTED, {SYS}, S.VALIDATION_RUNNING),
    ({S.VALIDATION_RUNNING}, E.VERIFIED, {SYS}, S.FIXED),
    ({S.VALIDATION_RUNNING}, E.VALIDATION_FAILED, {SYS}, S.REMEDIATION_PLANNED),
    (
        {S.CHANGE_PROPOSED, S.VALIDATION_RUNNING},
        E.PULL_REQUEST_CLOSED,
        {SYS},
        S.REMEDIATION_PLANNED,
    ),  # OP-22
    (ALL - {S.FIXED}, E.GONE_FROM_DEFAULT_BRANCH, {SYS}, S.FIXED),
    ({S.FIXED, S.FALSE_POSITIVE}, E.REAPPEARED, {SYS}, S.OPEN),
    ({S.ACCEPTED_RISK}, E.RISK_EXPIRED, {SYS}, S.OPEN),
    ({S.ACCEPTED_RISK}, E.SEVERITY_RAISED, {SYS}, S.OPEN),
]
EXPECTED = {
    (source, event, actor): target
    for sources, event, actors, target in TABLE
    for source in sources
    for actor in actors
}


def valid(actor: Actor) -> Context:
    """A context with every required field filled, valid for any event."""
    return Context(
        actor=actor,
        today=TODAY,
        measure=Measure.UPDATE_DIRECT,
        reason="Only used in a build script",
        expires_on=TODAY + timedelta(days=30),
        pull_request=12,
        evidence=("checks passed at abc123", "scan 44 without finding"),
        failure=ValidationFailure.FAILED,
        failed_checks=("test (ubuntu)",),
    )


def test_table_covers_every_event() -> None:
    assert {event for _, event, _, _ in TABLE} == set(Event)


@pytest.mark.parametrize("actor", list(Actor))
@pytest.mark.parametrize("event", list(Event))
@pytest.mark.parametrize("state", list(State))
def test_matrix(state: State, event: Event, actor: Actor) -> None:
    """AK-07.2: every row is executed, every other combination is invalid_transition."""
    expected = EXPECTED.get((state, event, actor))
    if expected is None:
        with pytest.raises(InvalidTransitionError) as info:
            transition(state, event, valid(actor))
        assert info.value.code == "invalid_transition"
    else:
        result = transition(state, event, valid(actor))
        assert (result.old_state, result.new_state, result.event, result.actor) == (
            state,
            expected,
            event,
            actor,
        )


def test_rejection_comes_before_field_checks() -> None:
    """A forbidden transition says so, even when its data is also missing."""
    with pytest.raises(InvalidTransitionError):
        transition(S.FIXED, E.PLAN, Context(Actor.USER, TODAY))


@pytest.mark.parametrize(
    ("state", "event", "ctx", "field"),
    [
        (S.OPEN, E.PLAN, Context(U, TODAY), "measure"),  # AK-07.3
        (S.OPEN, E.ACCEPT_RISK, Context(U, TODAY, expires_on=TODAY + timedelta(1)), "reason"),
        (
            S.OPEN,
            E.ACCEPT_RISK,
            Context(U, TODAY, reason="   ", expires_on=TODAY + timedelta(1)),
            "reason",
        ),
        (S.OPEN, E.ACCEPT_RISK, Context(U, TODAY, reason="ok"), "expires_on"),
        (S.OPEN, E.MARK_FALSE_POSITIVE, Context(U, TODAY), "reason"),  # AK-08.2
        (S.REMEDIATION_PLANNED, E.LINK_PULL_REQUEST, Context(U, TODAY), "pull_request"),
        (
            S.REMEDIATION_PLANNED,
            E.LINK_PULL_REQUEST,
            Context(U, TODAY, pull_request=0),
            "pull_request",
        ),
        (S.VALIDATION_RUNNING, E.VERIFIED, Context(SYS, TODAY), "evidence"),
        (S.VALIDATION_RUNNING, E.VALIDATION_FAILED, Context(SYS, TODAY), "failure"),
    ],
)
def test_required_fields(state: State, event: Event, ctx: Context, field: str) -> None:
    with pytest.raises(MissingRequiredFieldError) as info:
        transition(state, event, ctx)
    assert info.value.field == field
    assert info.value.code == "validation_error"


@pytest.mark.parametrize(
    ("days", "allowed"),
    [(-1, False), (0, False), (1, True), (MAX_RISK_DAYS, True), (MAX_RISK_DAYS + 1, False)],
)
def test_accepted_risk_expiry_limit(days: int, allowed: bool) -> None:
    """AK-08.1: expiry date in the future and at most 180 days ahead."""
    expires = TODAY + timedelta(days=days)
    ctx = Context(U, TODAY, reason="Not reachable", expires_on=expires)
    if allowed:
        result = transition(S.TRIAGED, E.ACCEPT_RISK, ctx)
        assert result.data == {"reason": "Not reachable", "expires_on": expires.isoformat()}
    else:
        with pytest.raises(MissingRequiredFieldError):
            transition(S.TRIAGED, E.ACCEPT_RISK, ctx)


def test_recorded_data() -> None:
    assert transition(S.OPEN, E.PLAN, valid(U)).data == {"measure": "update_direct"}
    assert transition(S.REMEDIATION_PLANNED, E.LINK_PULL_REQUEST, valid(SYS)).data == {
        "pull_request": 12
    }
    assert transition(S.VALIDATION_RUNNING, E.VALIDATION_FAILED, valid(SYS)).data == {
        "failure": "failed",
        "failed_checks": ["test (ubuntu)"],
    }
    assert transition(S.TRIAGED, E.MARK_FALSE_POSITIVE, valid(U)).data == {
        "reason": "Only used in a build script"
    }
    assert transition(S.OPEN, E.TRIAGE, valid(U)).data == {}


def test_gone_from_default_branch_is_marked() -> None:
    """AK-07.5: the shortcut to Fixed carries the note "not confirmed by CI"."""
    result = transition(S.ACCEPTED_RISK, E.GONE_FROM_DEFAULT_BRANCH, Context(SYS, TODAY))
    assert result.new_state is S.FIXED
    assert result.data == {"note": NOT_CONFIRMED_BY_CI}


def test_user_targets_and_events() -> None:
    assert user_targets(S.OPEN) == (
        S.TRIAGED,
        S.REMEDIATION_PLANNED,
        S.ACCEPTED_RISK,
        S.FALSE_POSITIVE,
    )
    assert user_targets(S.REMEDIATION_PLANNED) == (S.CHANGE_PROPOSED, S.ACCEPTED_RISK)
    assert user_targets(S.FIXED) == ()
    assert USER_EVENT_FOR_TARGET == {
        S.TRIAGED: E.TRIAGE,
        S.REMEDIATION_PLANNED: E.PLAN,
        S.ACCEPTED_RISK: E.ACCEPT_RISK,
        S.FALSE_POSITIVE: E.MARK_FALSE_POSITIVE,
        S.CHANGE_PROPOSED: E.LINK_PULL_REQUEST,
    }


steps = st.lists(st.tuples(st.sampled_from(list(Event)), st.sampled_from(list(Actor))), max_size=40)


@given(start=st.sampled_from(list(State)), steps=steps)
def test_any_sequence_of_events_keeps_a_valid_state(
    start: State, steps: list[tuple[Event, Actor]]
) -> None:
    """Hypothesis: allowed events always lead to one of the eight states (AK-07.1); rejected
    events change nothing; every way into Fixed carries evidence or the CI note."""
    state = start
    for event, actor in steps:
        try:
            result = transition(state, event, valid(actor))
        except InvalidTransitionError:
            assert (state, event, actor) not in EXPECTED
            continue
        assert result.new_state == EXPECTED[(state, event, actor)]
        if result.new_state is S.FIXED:
            assert "evidence" in result.data or result.data.get("note") == NOT_CONFIRMED_BY_CI
        state = result.new_state
        assert state in State


@pytest.mark.parametrize("failure", list(ValidationFailure))
def test_op_22_every_failure_reason_is_recorded(failure: ValidationFailure) -> None:
    """FR-CV-04 with OP-22: not_resolved and scan_failed go back to planned like failed checks."""
    ctx = Context(actor=SYS, today=TODAY, failure=failure)
    result = transition(S.VALIDATION_RUNNING, E.VALIDATION_FAILED, ctx)
    assert result.new_state is S.REMEDIATION_PLANNED
    assert result.data["failure"] == failure.value


def test_op_22_failure_reasons() -> None:
    assert {f.value for f in ValidationFailure} == {
        "failed",
        "no_checks",
        "not_resolved",
        "scan_failed",
    }
