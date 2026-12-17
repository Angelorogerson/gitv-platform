"""Automatic update through the GitV App (AP-6.6, 11 section 3, US-09, US-10).

- ``POST /findings/{id}/remediations`` starts an attempt (signed in, own installation).
- ``GET /findings/{id}/remediation`` returns the latest attempt of a finding, or null.
- ``GET /remediations/{id}`` returns one attempt.
- ``POST /remediations/{id}/refresh`` reads GitHub again (at most every 30 seconds).
- ``GET /remediations/{id}/report`` is the remediation report (FR-RA-05), JSON or Markdown.
"""

from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Path, Response
from pydantic import BaseModel

from gitv import __version__
from gitv.adapters.postgres.remediations import RemediationRecord
from gitv.api.auth import WritingSession
from gitv.api.container import Container, get_container
from gitv.api.problems import ProblemError
from gitv.api.routes import NOT_FOUND, draft_input, finding_with_plans, report_response
from gitv.domain.audit.chain import chain_status
from gitv.domain.remediation.drafts import pull_request_draft
from gitv.domain.remediation.verification import REFRESH_INTERVAL
from gitv.services.remediation_service import (
    RefreshTooSoonError,
    RemediationService,
    StartRequest,
)
from gitv.services.report_service import remediation_report, remediation_report_markdown
from gitv.services.state_service import FindingStateService, SignedInUser

router = APIRouter(prefix="/api/v1", tags=["remediation"])
Deps = Annotated[Container, Depends(get_container)]
MAX_ID = 2**63 - 1
FindingId = Annotated[int, Path(ge=1, le=MAX_ID)]
RemediationId = Annotated[int, Path(ge=1, le=MAX_ID)]


class RemediationIn(BaseModel):
    confirm_major: bool = False


class CheckOut(BaseModel):
    name: str
    status: str
    conclusion: str | None
    url: str | None


class FailureOut(BaseModel):
    code: str | None
    detail: str | None
    url: str | None


class RemediationOut(BaseModel):
    id: int
    finding_id: int
    step: str
    package: str
    ecosystem: str
    installed_version: str
    target_version: str
    major_update: bool
    branch: str
    workflow_run_url: str | None
    pr_number: int | None
    pr_url: str | None
    head_sha: str | None
    validation: str | None
    checks: list[CheckOut]
    failure: FailureOut | None
    before_scan_id: int
    branch_scan_id: int | None
    after_scan_id: int | None
    created_at: datetime
    refreshed_at: datetime | None
    finished_at: datetime | None
    next_refresh_at: datetime | None


def _out(record: RemediationRecord) -> RemediationOut:
    failure = None
    if record.failure_code or record.failure_detail:
        failure = FailureOut(
            code=record.failure_code, detail=record.failure_detail, url=record.failure_url
        )
    next_refresh = None
    if not record.finished and record.refreshed_at is not None:
        next_refresh = record.refreshed_at + REFRESH_INTERVAL
    return RemediationOut(
        id=record.id,
        finding_id=record.finding_id,
        step=record.step,
        package=record.package,
        ecosystem=record.ecosystem,
        installed_version=record.installed_version,
        target_version=record.target_version,
        major_update=record.major_update,
        branch=record.branch,
        workflow_run_url=record.workflow_run_url,
        pr_number=record.pr_number,
        pr_url=record.pr_url,
        head_sha=record.head_sha,
        validation=record.validation,
        checks=[CheckOut(**c) for c in record.checks],
        failure=failure,
        before_scan_id=record.before_scan_id,
        branch_scan_id=record.branch_scan_id,
        after_scan_id=record.after_scan_id,
        created_at=record.created_at,
        refreshed_at=record.refreshed_at,
        finished_at=record.finished_at,
        next_refresh_at=next_refresh,
    )


def _service(deps: Container) -> RemediationService:
    if (
        deps.states is None
        or deps.installations is None
        or deps.remediations is None
        or deps.writer is None
    ):
        raise ProblemError(503, "installation_unavailable", "Automatic updates need the GitV App")
    owners = FindingStateService(deps.states, deps.installations, deps.clock)
    return RemediationService(
        deps.states, owners, deps.remediations, deps.writer, deps.host, deps.store, deps.clock
    )


def _user(session: Any) -> SignedInUser:
    info = session.info
    return SignedInUser(info.user_id, info.github_id, info.login)


@router.post(
    "/findings/{finding_id}/remediations",
    response_model=RemediationOut,
    status_code=201,
    responses={401: {}, 403: {}, 404: {}, 409: {}, 422: {}, 503: {}},
)
async def start_remediation(
    finding_id: FindingId, body: RemediationIn, session: WritingSession, deps: Deps
) -> RemediationOut:
    service = _service(deps)
    detail, plans = await finding_with_plans(finding_id, deps)
    if not plans:
        raise NOT_FOUND
    plan = plans[0]
    draft = pull_request_draft(draft_input(detail, plan))
    title = draft.title if draft else f"Update {plan.name} to {plan.candidate}"
    text = draft.body if draft else title
    record = await service.start(
        finding_id,
        _user(session),
        StartRequest(
            plan=plan,
            before_scan_id=int(detail["last_seen_scan"]),
            pr_title=title,
            pr_body=text,
            confirm_major=body.confirm_major,
        ),
    )
    return _out(record)


@router.get(
    "/findings/{finding_id}/remediation", response_model=RemediationOut | None, responses={404: {}}
)
async def latest_remediation(finding_id: FindingId, deps: Deps) -> RemediationOut | None:
    if deps.remediations is None:
        return None
    if await deps.read.finding_detail(finding_id) is None:
        raise NOT_FOUND
    record = await deps.remediations.latest_for_finding(finding_id)
    return None if record is None else _out(record)


@router.get("/remediations/{remediation_id}", response_model=RemediationOut, responses={404: {}})
async def get_remediation(remediation_id: RemediationId, deps: Deps) -> RemediationOut:
    if deps.remediations is None:
        raise NOT_FOUND
    record = await deps.remediations.get(remediation_id)
    if record is None:
        raise NOT_FOUND
    return _out(record)


@router.get(
    "/remediations/{remediation_id}/report",
    responses={200: {"content": {"application/json": {}, "text/markdown": {}}}, 404: {}},
)
async def get_remediation_report(
    remediation_id: RemediationId, deps: Deps, format: Literal["json", "md"] = "json"
) -> Response:
    """FR-RA-05: finding, plan, history, pull request, checks, before and after, chain check."""
    if deps.remediations is None:
        raise NOT_FOUND
    record = await deps.remediations.get(remediation_id)
    if record is None:
        raise NOT_FOUND
    finding = await deps.read.finding_detail(record.finding_id)
    if finding is None:
        raise NOT_FOUND
    chain = chain_status(await deps.read.audit_trail())
    report = remediation_report(record, finding, chain, __version__)
    return report_response(report, remediation_report_markdown, format)


@router.post(
    "/remediations/{remediation_id}/refresh",
    response_model=RemediationOut,
    responses={401: {}, 403: {}, 404: {}, 429: {}, 503: {}},
)
async def refresh_remediation(
    remediation_id: RemediationId, session: WritingSession, deps: Deps, response: Response
) -> RemediationOut:
    service = _service(deps)
    try:
        record = await service.refresh(remediation_id, _user(session))
    except RefreshTooSoonError as exc:
        raise ProblemError(
            429,
            exc.code,
            str(exc),
            headers={"Retry-After": str(int(REFRESH_INTERVAL.total_seconds()))},
        ) from exc
    del response
    return _out(record)
