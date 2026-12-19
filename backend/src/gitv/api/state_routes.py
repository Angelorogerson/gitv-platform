"""POST /findings/{id}/transitions (AP-5.6, 11 section 3, US-07, US-08)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field

from gitv.api.auth import WritingSession
from gitv.api.container import Container, get_container
from gitv.api.problems import ProblemError
from gitv.domain.remediation.workflow import Measure, State
from gitv.services.state_service import FindingStateService, SignedInUser, StateChange

router = APIRouter(prefix="/api/v1")
Deps = Annotated[Container, Depends(get_container)]
FindingId = Annotated[int, Path(ge=1, le=2**63 - 1)]


class TransitionIn(BaseModel):
    target: State
    measure: Measure | None = None
    reason: Annotated[str | None, Field(max_length=2000)] = None
    expires_on: date | None = None
    pull_request: Annotated[int | None, Field(ge=1, le=2**31 - 1)] = None


class TransitionOut(BaseModel):
    state: State
    allowed_targets: list[State]


@router.post(
    "/findings/{finding_id}/transitions",
    response_model=TransitionOut,
    responses={401: {}, 403: {}, 404: {}, 409: {}, 422: {}},
)
async def change_state(
    finding_id: FindingId, body: TransitionIn, session: WritingSession, deps: Deps
) -> TransitionOut:
    if deps.states is None or deps.installations is None:
        raise ProblemError(
            503, "installation_unavailable", "Ownership cannot be checked without the GitV App"
        )
    service = FindingStateService(deps.states, deps.installations, deps.clock)
    info = session.info
    result = await service.change(
        finding_id,
        SignedInUser(info.user_id, info.github_id, info.login),
        StateChange(
            target=body.target,
            measure=body.measure,
            reason=body.reason,
            expires_on=body.expires_on,
            pull_request=body.pull_request,
        ),
    )
    return TransitionOut(state=result.state, allowed_targets=list(result.allowed_targets))
