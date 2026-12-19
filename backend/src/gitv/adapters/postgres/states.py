"""Finding states in PostgreSQL (AP-5.6, FR-RW-02, FR-RA-01, AK-07.7).

``apply`` changes the state only if it is still the state the transition was computed from
(optimistic check), and writes exactly one audit event in the same transaction. Accepted
Risk and False Positive also get a row in ``risk_decisions`` with the reason and expiry.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.postgres.store import append_audit
from gitv.adapters.postgres.tables import findings, repositories, risk_decisions
from gitv.domain.errors import GitvError
from gitv.domain.remediation.workflow import State, Transition

RISK_KINDS = {State.ACCEPTED_RISK: "accepted_risk", State.FALSE_POSITIVE: "false_positive"}


class StateConflictError(GitvError):
    """The finding changed state between reading and writing (API: 409)."""

    code = "state_conflict"
    status = 409


@dataclass(frozen=True, slots=True)
class FindingState:
    id: int
    repository_id: int
    owner: str
    name: str
    state: State


class PostgresFindingStates:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def load(self, finding_id: int) -> FindingState | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    select(
                        findings.c.id,
                        findings.c.repository_id,
                        findings.c.state,
                        repositories.c.owner,
                        repositories.c.name,
                    )
                    .join(repositories, repositories.c.id == findings.c.repository_id)
                    .where(findings.c.id == finding_id)
                )
            ).first()
        if row is None:
            return None
        return FindingState(
            int(row.id), int(row.repository_id), str(row.owner), str(row.name), State(row.state)
        )

    async def apply(
        self,
        finding: FindingState,
        change: Transition,
        actor: str,
        user_id: int | None,
        now: datetime,
    ) -> None:
        data: dict[str, Any] = dict(change.data)
        reason = data.pop("reason", None) or data.pop("note", None)
        async with self._engine.begin() as conn:
            result = await conn.execute(
                update(findings)
                .where(findings.c.id == finding.id, findings.c.state == change.old_state.value)
                .values(state=change.new_state.value)
            )
            if result.rowcount != 1:
                raise StateConflictError("The finding was changed in the meantime")
            await append_audit(
                conn,
                repository_id=finding.repository_id,
                finding_id=finding.id,
                at=now,
                actor=actor,
                type="state_changed",
                old_value=change.old_state.value,
                new_value=change.new_state.value,
                reason=reason,
                refs={"event": change.event.value, **data},
            )
            kind = RISK_KINDS.get(change.new_state)
            if kind is not None and user_id is not None and reason:
                expires = change.data.get("expires_on")
                await conn.execute(
                    risk_decisions.insert().values(
                        finding_id=finding.id,
                        kind=kind,
                        reason=reason,
                        expires_on=date.fromisoformat(expires) if expires else None,
                        user_id=user_id,
                        created_at=now,
                    )
                )
