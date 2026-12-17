"""State changes the system makes after a scan of the default branch (FR-RW-02, FA-23).

Pure function: input is what was known before the scan and what the scan found; output is
one transition per affected finding, computed with the state machine itself, so these rows
of FR-RW-02 have no second implementation.

- Fixed and seen again: Open (AK-07.4).
- False Positive and seen again after it was missing in the previous scan: Open. A false
  positive that is still reported is not "reappearing", it is the reason for the label.
- Accepted Risk with expiry reached: Open (AK-08.3); with higher severity: Open (AK-08.4).
- Any state except Fixed and not seen any more: Fixed, "not confirmed by CI" (AK-07.5).
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from gitv.domain.advisories.models import SeverityLevel
from gitv.domain.remediation.workflow import Actor, Context, Event, State, Transition, transition


@dataclass(frozen=True, slots=True)
class KnownFinding:
    id: int
    state: State
    severity: SeverityLevel
    last_seen_scan: int
    risk_expires_on: date | None = None


def _event(
    known: KnownFinding, seen: SeverityLevel | None, previous_scan: int | None, today: date
) -> Event | None:
    if seen is None:
        return None if known.state is State.FIXED else Event.GONE_FROM_DEFAULT_BRANCH
    if known.state is State.FIXED:
        return Event.REAPPEARED
    if known.state is State.FALSE_POSITIVE and known.last_seen_scan != previous_scan:
        return Event.REAPPEARED
    if known.state is State.ACCEPTED_RISK:
        if known.risk_expires_on is not None and known.risk_expires_on <= today:
            return Event.RISK_EXPIRED
        if seen.rank > known.severity.rank:
            return Event.SEVERITY_RAISED
    return None


def system_events(
    known: Sequence[KnownFinding],
    seen: Mapping[int, SeverityLevel],
    previous_scan: int | None,
    today: date,
    verifying: Collection[int] = (),
) -> list[tuple[int, Transition]]:
    """Transitions for findings known before the scan; ``seen`` maps finding id to severity.

    Findings in ``verifying`` have an unfinished remediation: GitV confirms their fix itself
    with evidence (FR-CV-05), so "gone from the default branch" is not applied to them.
    """
    ctx = Context(actor=Actor.SYSTEM, today=today)
    changes = []
    for finding in known:
        event = _event(finding, seen.get(finding.id), previous_scan, today)
        if event is Event.GONE_FROM_DEFAULT_BRANCH and finding.id in verifying:
            continue
        if event is not None:
            changes.append((finding.id, transition(finding.state, event, ctx)))
    return changes
