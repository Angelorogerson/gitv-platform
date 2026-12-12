"""FR-RA-03: hash chain."""

from datetime import UTC, datetime
from typing import Any

from gitv.domain.audit.chain import event_hash, first_break


def chain(count: int) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    previous = None
    for i in range(count):
        event: dict[str, Any] = {
            "repository_id": 1,
            "finding_id": i,
            "at": datetime(2026, 12, 12, tzinfo=UTC),
            "actor": "system",
            "type": "priority_changed",
            "old_value": "2",
            "new_value": "1",
            "reason": None,
            "refs": {"scan_id": 7},
            "prev_hash": previous,
        }
        event["hash"] = event_hash(event, previous)
        previous = event["hash"]
        events.append(event)
    return events


def test_fr_ra_03_intact_chain() -> None:
    assert first_break(chain(4)) is None


def test_fr_ra_03_changed_content_is_detected() -> None:
    events = chain(4)
    events[2]["new_value"] = "4"
    assert first_break(events) == 2


def test_fr_ra_03_removed_event_is_detected() -> None:
    events = chain(4)
    del events[1]
    assert first_break(events) == 1


def test_fr_ra_03_hash_depends_on_previous() -> None:
    event = chain(1)[0]
    assert event_hash(event, None) != event_hash(event, "0" * 64)
