"""Remediation workflow as a pure state machine (FR-RW-01, FR-RW-02, AP-5.1).

``transition(state, event, context)`` returns the new state with the data that has to be
recorded, or raises. It reads no clock and no database: "today" comes in the context, so the
same input always gives the same result. Every combination of state and event that is not in
``RULES`` is rejected with ``invalid_transition`` (FR-RW-02, last sentence).
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum
from typing import Any

from gitv.domain.errors import GitvError

MAX_RISK_DAYS = 180  # FR-RW-02: Accepted Risk expires after at most 180 days
NOT_CONFIRMED_BY_CI = "not confirmed by CI"  # FR-RW-02, note on the shortcut to Fixed


class State(StrEnum):
    OPEN = "open"
    TRIAGED = "triaged"
    REMEDIATION_PLANNED = "remediation_planned"
    CHANGE_PROPOSED = "change_proposed"
    VALIDATION_RUNNING = "validation_running"
    FIXED = "fixed"
    ACCEPTED_RISK = "accepted_risk"
    FALSE_POSITIVE = "false_positive"


class Actor(StrEnum):
    USER = "user"
    SYSTEM = "system"


class Measure(StrEnum):
    """FR-RW-04."""

    UPDATE_DIRECT = "update_direct"
    UPDATE_PARENT = "update_parent"
    NO_FIX_MONITOR = "no_fix_monitor"
    MANUAL = "manual"


class ValidationFailure(StrEnum):
    """Reasons that send a finding back to Remediation Planned (FR-CV-03, FR-CV-04, OP-22)."""

    FAILED = "failed"
    NO_CHECKS = "no_checks"
    NOT_RESOLVED = "not_resolved"  # OP-22: a scan of the branch or default branch still has it
    SCAN_FAILED = "scan_failed"  # OP-22: the verification scan did not complete


class Event(StrEnum):
    """One event per row of the table in FR-RW-02."""

    TRIAGE = "triage"
    PLAN = "plan"
    ACCEPT_RISK = "accept_risk"
    MARK_FALSE_POSITIVE = "mark_false_positive"
    LINK_PULL_REQUEST = "link_pull_request"
    CHECKS_STARTED = "checks_started"
    VERIFIED = "verified"
    VALIDATION_FAILED = "validation_failed"
    PULL_REQUEST_CLOSED = "pull_request_closed"
    GONE_FROM_DEFAULT_BRANCH = "gone_from_default_branch"
    REAPPEARED = "reappeared"
    RISK_EXPIRED = "risk_expired"
    SEVERITY_RAISED = "severity_raised"


@dataclass(frozen=True, slots=True)
class Context:
    """Who triggers the event, the current day and the required data of FR-RW-02."""

    actor: Actor
    today: date
    measure: Measure | None = None
    reason: str | None = None
    expires_on: date | None = None
    pull_request: int | None = None
    evidence: tuple[str, ...] = ()
    failure: ValidationFailure | None = None
    failed_checks: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Transition:
    """Result of an allowed event: the new state and what has to be recorded with it."""

    old_state: State
    new_state: State
    event: Event
    actor: Actor
    data: dict[str, Any] = field(default_factory=dict)


class InvalidTransitionError(GitvError):
    code = "invalid_transition"
    status = 409

    def __init__(self, state: State, event: Event, actor: Actor) -> None:
        super().__init__(f"{event.value} by {actor.value} is not allowed in state {state.value}")
        self.state = state
        self.event = event
        self.actor = actor


class MissingRequiredFieldError(GitvError):
    """A required field of FR-RW-02 is missing or out of range (API: 422 validation_error)."""

    code = "validation_error"

    def __init__(self, field_name: str, message: str) -> None:
        super().__init__(message)
        self.field = field_name


Check = Callable[[Context], dict[str, Any]]


def _nothing(_: Context) -> dict[str, Any]:
    return {}


def _reason(ctx: Context) -> str:
    reason = (ctx.reason or "").strip()
    if not reason:
        raise MissingRequiredFieldError("reason", "A reason is required")
    return reason


def _measure(ctx: Context) -> dict[str, Any]:
    if ctx.measure is None:
        raise MissingRequiredFieldError("measure", "A measure is required")
    return {"measure": ctx.measure.value}


def _accept_risk(ctx: Context) -> dict[str, Any]:
    reason = _reason(ctx)
    if ctx.expires_on is None:
        raise MissingRequiredFieldError("expires_on", "An expiry date is required")
    if ctx.expires_on <= ctx.today:
        raise MissingRequiredFieldError("expires_on", "The expiry date must be in the future")
    if ctx.expires_on > ctx.today + timedelta(days=MAX_RISK_DAYS):
        raise MissingRequiredFieldError(
            "expires_on", f"The expiry date may be at most {MAX_RISK_DAYS} days ahead"
        )
    return {"reason": reason, "expires_on": ctx.expires_on.isoformat()}


def _false_positive(ctx: Context) -> dict[str, Any]:
    return {"reason": _reason(ctx)}


def _pull_request(ctx: Context) -> dict[str, Any]:
    if ctx.pull_request is None or ctx.pull_request < 1:
        raise MissingRequiredFieldError("pull_request", "A pull request number is required")
    return {"pull_request": ctx.pull_request}


def _evidence(ctx: Context) -> dict[str, Any]:
    if not ctx.evidence:
        raise MissingRequiredFieldError("evidence", "Evidence is required (FR-CV-05)")
    return {"evidence": list(ctx.evidence)}


def _failure(ctx: Context) -> dict[str, Any]:
    if ctx.failure is None:
        raise MissingRequiredFieldError("failure", "The failed assessment is required (FR-CV-04)")
    return {"failure": ctx.failure.value, "failed_checks": list(ctx.failed_checks)}


def _not_confirmed(_: Context) -> dict[str, Any]:
    return {"note": NOT_CONFIRMED_BY_CI}


@dataclass(frozen=True, slots=True)
class Rule:
    sources: frozenset[State]
    target: State
    actors: frozenset[Actor]
    check: Check = _nothing


S = State
USER = frozenset({Actor.USER})
SYSTEM = frozenset({Actor.SYSTEM})
BOTH = frozenset({Actor.USER, Actor.SYSTEM})

# The table of FR-RW-02, one rule per row.
RULES: dict[Event, Rule] = {
    Event.TRIAGE: Rule(frozenset({S.OPEN}), S.TRIAGED, USER),
    Event.PLAN: Rule(frozenset({S.OPEN, S.TRIAGED}), S.REMEDIATION_PLANNED, USER, _measure),
    Event.ACCEPT_RISK: Rule(
        frozenset({S.OPEN, S.TRIAGED, S.REMEDIATION_PLANNED}), S.ACCEPTED_RISK, USER, _accept_risk
    ),
    Event.MARK_FALSE_POSITIVE: Rule(
        frozenset({S.OPEN, S.TRIAGED}), S.FALSE_POSITIVE, USER, _false_positive
    ),
    Event.LINK_PULL_REQUEST: Rule(
        frozenset({S.REMEDIATION_PLANNED}), S.CHANGE_PROPOSED, BOTH, _pull_request
    ),
    Event.CHECKS_STARTED: Rule(frozenset({S.CHANGE_PROPOSED}), S.VALIDATION_RUNNING, SYSTEM),
    Event.VERIFIED: Rule(frozenset({S.VALIDATION_RUNNING}), S.FIXED, SYSTEM, _evidence),
    Event.VALIDATION_FAILED: Rule(
        frozenset({S.VALIDATION_RUNNING}), S.REMEDIATION_PLANNED, SYSTEM, _failure
    ),
    Event.PULL_REQUEST_CLOSED: Rule(  # OP-22: also from Validation Running
        frozenset({S.CHANGE_PROPOSED, S.VALIDATION_RUNNING}), S.REMEDIATION_PLANNED, SYSTEM
    ),
    Event.GONE_FROM_DEFAULT_BRANCH: Rule(
        frozenset(State) - {S.FIXED}, S.FIXED, SYSTEM, _not_confirmed
    ),
    Event.REAPPEARED: Rule(frozenset({S.FIXED, S.FALSE_POSITIVE}), S.OPEN, SYSTEM),
    Event.RISK_EXPIRED: Rule(frozenset({S.ACCEPTED_RISK}), S.OPEN, SYSTEM),
    Event.SEVERITY_RAISED: Rule(frozenset({S.ACCEPTED_RISK}), S.OPEN, SYSTEM),
}


def is_allowed(state: State, event: Event, actor: Actor) -> bool:
    rule = RULES[event]
    return state in rule.sources and actor in rule.actors


def transition(state: State, event: Event, ctx: Context) -> Transition:
    """Apply one event. Order of checks: is the transition allowed at all, then its data."""
    if not is_allowed(state, event, ctx.actor):
        raise InvalidTransitionError(state, event, ctx.actor)
    rule = RULES[event]
    return Transition(state, rule.target, event, ctx.actor, rule.check(ctx))


def user_targets(state: State) -> tuple[State, ...]:
    """States a user can move a finding to from ``state``, in the order of FR-RW-01."""
    targets = {rule.target for event, rule in RULES.items() if is_allowed(state, event, Actor.USER)}
    return tuple(s for s in State if s in targets)


USER_EVENT_FOR_TARGET: dict[State, Event] = {
    RULES[event].target: event for event in Event if Actor.USER in RULES[event].actors
}
