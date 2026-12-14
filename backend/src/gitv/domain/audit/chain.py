"""Hash chain of the audit trail (FR-RA-03)."""

import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

HASHED_FIELDS = (
    "repository_id",
    "finding_id",
    "at",
    "actor",
    "type",
    "old_value",
    "new_value",
    "reason",
    "refs",
)


def _canonical(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def event_hash(event: Mapping[str, Any], prev_hash: str | None) -> str:
    """SHA-256 over the canonical JSON of the event fields and the previous hash."""
    content = {name: _canonical(event.get(name)) for name in HASHED_FIELDS}
    content["prev_hash"] = prev_hash
    data = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()


def first_break(events: Sequence[Mapping[str, Any]]) -> int | None:
    """Index of the first event whose hash or link does not match, or None."""
    previous: str | None = None
    for index, event in enumerate(events):
        if event.get("prev_hash") != previous or event.get("hash") != event_hash(event, previous):
            return index
        previous = str(event["hash"])
    return None


def chain_status(events: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Result of the chain check for the report (SEC-09): intact, count, first broken id."""
    index = first_break(events)
    return {
        "intact": index is None,
        "events": len(events),
        "first_break_id": None if index is None else events[index].get("id"),
    }
