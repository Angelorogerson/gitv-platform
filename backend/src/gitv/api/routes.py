"""Stage-A endpoints (11 section 2, AP-4.1)."""

from collections.abc import Callable
from datetime import timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from pydantic import Field

from gitv import __version__
from gitv.adapters.postgres.read_model import MAX_LIMIT, decode_cursor, encode_cursor
from gitv.api.container import Container, get_container
from gitv.api.problems import ProblemError
from gitv.api.schemas import (
    ComparisonOut,
    ComponentPage,
    DraftsOut,
    FindingDetail,
    FindingPage,
    FindingRef,
    Health,
    PackageChangeOut,
    Rename,
    RepositoryOverview,
    ScanRequest,
    ScanSummary,
)
from gitv.api.security import client_key
from gitv.domain.audit.chain import chain_status
from gitv.domain.dependencies.models import Ecosystem
from gitv.domain.findings.compare import FindingSnapshot, compare_scans
from gitv.domain.priority.rules import DUE_DAYS
from gitv.domain.remediation.drafts import DraftInput, issue_draft, pull_request_draft
from gitv.domain.remediation.plan import Plan, PlanFinding, PlanInput, make_plan
from gitv.domain.remediation.workflow import State, user_targets
from gitv.domain.repository.ref import parse_repo_url
from gitv.ports.repository_host import (
    RateLimitedError,
    RepositoryHostUnavailableError,
    RepositoryNotFoundError,
)
from gitv.services.collect import resolve_head
from gitv.services.report_service import (
    canonical_json,
    scan_report,
    scan_report_markdown,
    schema_text,
)

MARKDOWN = "text/markdown; charset=utf-8"

router = APIRouter(prefix="/api/v1")
Deps = Annotated[Container, Depends(get_container)]
NOT_FOUND = ProblemError(404, "not_found", "Not found")
MAX_ID = 2**63 - 1  # bigint; larger ids would reach the database as an error
ScanId = Annotated[int, Path(ge=1, le=MAX_ID)]
FindingId = Annotated[int, Path(ge=1, le=MAX_ID)]
QueryId = Annotated[int, Query(ge=1, le=MAX_ID)]
Name = Annotated[str, Path(min_length=1, max_length=100)]


def _offset(cursor: str | None) -> int:
    try:
        return decode_cursor(cursor)
    except ValueError as exc:
        raise ProblemError(422, "invalid_cursor", "Invalid cursor") from exc


async def _enforce_limits(request: Request, deps: Container) -> None:
    """5 scans per hour and address, 200 per day in total (12, 11 section 1)."""
    now = deps.clock.now()
    hour = now.replace(minute=0, second=0, microsecond=0)
    day = hour.replace(hour=0)
    key = client_key(request, deps.settings.trusted_proxy_hops)
    if await deps.limiter.hit(key, hour) > deps.settings.scans_per_hour_per_ip:
        retry = int((hour + timedelta(hours=1) - now).total_seconds()) + 1
        raise ProblemError(
            429, "rate_limit_exceeded", "Too many scans from this address in this hour",
            headers={"Retry-After": str(retry)},
        )  # fmt: skip
    if await deps.limiter.hit("global", day) > deps.settings.scans_per_day:
        retry = int((day + timedelta(days=1) - now).total_seconds()) + 1
        raise ProblemError(
            429, "daily_limit_exceeded", "Daily scan limit of GitV reached",
            headers={"Retry-After": str(retry)},
        )  # fmt: skip


@router.post(
    "/scans",
    status_code=202,
    response_model=ScanSummary,
    responses={200: {"model": ScanSummary, "description": "Existing scan of this commit"}},
)
async def create_scan(
    body: ScanRequest, request: Request, response: Response, deps: Deps
) -> ScanSummary:
    ref = parse_repo_url(body.url)  # 422 invalid_repository_url
    await _enforce_limits(request, deps)
    try:
        info, sha = await resolve_head(deps.host, ref)
    except RepositoryNotFoundError as exc:
        raise ProblemError(404, exc.code, "Repository not found or not public") from exc
    except RateLimitedError as exc:
        reset = exc.reset_at.isoformat() if exc.reset_at else None
        raise ProblemError(503, exc.code, "GitHub rate limit exhausted", reset_at=reset) from exc
    except RepositoryHostUnavailableError as exc:
        raise ProblemError(503, exc.code, "GitHub is not reachable") from exc
    repository_id = await deps.store.upsert_repository(info)
    existing = await deps.store.find_reusable_scan(repository_id, sha, "manual")
    if existing is not None:
        response.status_code = 200
        return await _summary(deps, existing.id)
    if await deps.store.queued_count() >= deps.settings.max_queue:
        raise ProblemError(
            503, "queue_full", "Too many scans are waiting", headers={"Retry-After": "60"}
        )
    scan = await deps.store.create_scan(repository_id, sha, "manual", __version__, deps.clock.now())
    response.headers["Location"] = f"/api/v1/scans/{scan.id}"
    return await _summary(deps, scan.id)


async def _summary(deps: Container, scan_id: int) -> ScanSummary:
    summary = await deps.read.scan_summary(scan_id)
    if summary is None:
        raise NOT_FOUND
    return ScanSummary.model_validate(summary)


@router.get("/scans/{scan_id}", response_model=ScanSummary)
async def get_scan(scan_id: ScanId, deps: Deps) -> ScanSummary:
    return await _summary(deps, scan_id)


@router.get("/scans/{scan_id}/findings", response_model=FindingPage)
async def list_findings(
    scan_id: ScanId,
    deps: Deps,
    priority: Annotated[list[Annotated[int, Field(ge=1, le=4)]] | None, Query()] = None,
    severity: Annotated[
        list[Literal["critical", "high", "medium", "low", "unknown"]] | None, Query()
    ] = None,
    scope: Literal["prod", "dev"] | None = None,
    direct: bool | None = None,
    state: Annotated[list[str] | None, Query(max_length=30)] = None,
    sort: Literal["priority", "package"] = "priority",
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 50,
    cursor: Annotated[str | None, Query(max_length=40)] = None,
) -> FindingPage:
    await _summary(deps, scan_id)
    offset = _offset(cursor)
    items, more = await deps.read.scan_findings(
        scan_id,
        priority=priority,
        severity=list(severity) if severity else None,
        scope=scope,
        direct=direct,
        state=state,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return FindingPage.model_validate(
        {"items": items, "next_cursor": encode_cursor(offset + limit) if more else None}
    )


@router.get("/scans/{scan_id}/components", response_model=ComponentPage)
async def list_components(
    scan_id: ScanId,
    deps: Deps,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 50,
    cursor: Annotated[str | None, Query(max_length=40)] = None,
) -> ComponentPage:
    await _summary(deps, scan_id)
    offset = _offset(cursor)
    items, more = await deps.read.scan_components(scan_id, limit, offset)
    return ComponentPage.model_validate(
        {"items": items, "next_cursor": encode_cursor(offset + limit) if more else None}
    )


@router.get(
    "/scans/{scan_id}/report",
    responses={200: {"content": {"application/json": {}, "text/markdown": {}}}},
)
async def get_report(
    scan_id: ScanId, deps: Deps, format: Literal["json", "md"] = "json"
) -> Response:
    summary = await deps.read.scan_summary(scan_id)
    if summary is None:
        raise NOT_FOUND
    if summary["status"] != "finished":
        raise ProblemError(409, "scan_not_finished", "The scan is still running")
    findings, _ = await deps.read.scan_findings(scan_id, limit=10_000)
    report = scan_report(summary, findings, chain_status(await deps.read.audit_trail()))
    return report_response(report, scan_report_markdown, format)


def report_response(
    report: dict[str, Any], markdown: Callable[[dict[str, Any]], str], format: str
) -> Response:
    """FR-RA-06: byte-stable JSON or Markdown, both UTF-8."""
    if format == "md":
        return Response(markdown(report).encode("utf-8"), media_type=MARKDOWN)
    return Response(canonical_json(report), media_type="application/json")


@router.get(
    "/schemas/{name}.json",
    responses={200: {"content": {"application/schema+json": {}}}, 404: {}},
)
async def get_schema(name: Literal["scan-report", "remediation-report"]) -> Response:
    """Published JSON schema of a report (FR-RA-06)."""
    return Response(schema_text(name).encode("utf-8"), media_type="application/schema+json")


@router.get("/repositories/{owner}/{repo}", response_model=RepositoryOverview)
async def get_repository(owner: Name, repo: Name, deps: Deps) -> RepositoryOverview:
    overview = await deps.read.repository_overview(owner, repo)
    if overview is None:
        raise NOT_FOUND
    return RepositoryOverview.model_validate(overview)


def _ref(snapshot: FindingSnapshot) -> FindingRef:
    key = snapshot.key
    return FindingRef(
        ecosystem=key.ecosystem,
        package_name=key.package_name,
        group_key=key.group_key,
        ids=sorted(snapshot.ids),
    )


@router.get("/repositories/{owner}/{repo}/compare", response_model=ComparisonOut)
async def compare(
    owner: Name, repo: Name, base: QueryId, head: QueryId, deps: Deps
) -> ComparisonOut:
    overview = await deps.read.repository_overview(owner, repo)
    if overview is None:
        raise NOT_FOUND
    for scan_id in (base, head):
        scan = await deps.store.get_scan(scan_id)
        if scan is None or (scan.owner.lower(), scan.name.lower()) != (owner.lower(), repo.lower()):
            raise NOT_FOUND
        if scan.outcome != "completed":
            raise ProblemError(422, "scan_not_comparable", "Only completed scans can be compared")
    before, after = await deps.store.snapshot(base), await deps.store.snapshot(head)
    result = compare_scans(before.findings, after.findings, before.packages, after.packages)
    return ComparisonOut(
        base=base,
        head=head,
        fixed=[_ref(f) for f in result.fixed],
        new=[_ref(f) for f in result.new],
        unchanged=[_ref(f) for f in result.unchanged],
        renamed=[Rename(before=_ref(a), after=_ref(b)) for a, b in result.renamed],
        changed_packages=[
            PackageChangeOut(
                ecosystem=c.ecosystem,
                name=c.name,
                old_versions=list(c.old_versions),
                new_versions=list(c.new_versions),
            )
            for c in result.changed_packages
        ],
    )


def _plan(ecosystem: str, occurrence: dict[str, Any]) -> Plan:
    """FR-RW-03 to FR-RW-05 for one occurrence, from all findings of its package version."""
    return make_plan(
        PlanInput(
            ecosystem=Ecosystem(ecosystem),
            name=occurrence["package_name"],
            installed=occurrence["version"],
            lockfile=occurrence["lockfile"],
            direct=occurrence["direct"],
            path=tuple(occurrence["path"]),
            findings=tuple(
                PlanFinding(p["display_id"], p["fixed_version"])
                for p in occurrence["package_findings"]
            ),
        )
    )


async def finding_with_plans(finding_id: int, deps: Container) -> tuple[dict[str, Any], list[Plan]]:
    detail = await deps.read.finding_detail(finding_id)
    if detail is None:
        raise NOT_FOUND
    plans = [_plan(detail["ecosystem"], o) for o in detail["occurrences"]]
    for occurrence, plan in zip(detail["occurrences"], plans, strict=True):
        occurrence["plan"] = plan.as_json()
    return detail, plans


@router.get("/findings/{finding_id}", response_model=FindingDetail)
async def get_finding(finding_id: FindingId, deps: Deps) -> FindingDetail:
    detail, _ = await finding_with_plans(finding_id, deps)
    detail["due_days"] = DUE_DAYS.get(detail["priority"])
    detail["allowed_targets"] = [s.value for s in user_targets(State(detail["state"]))]
    detail["links"] = [
        {"id": i, "url": f"https://osv.dev/vulnerability/{i}"} for i in detail["advisory"]["ids"]
    ]
    return FindingDetail.model_validate(detail)


def draft_input(detail: dict[str, Any], plan: Plan) -> DraftInput:
    """Draft input for the most urgent occurrence (the first one)."""
    occurrence = detail["occurrences"][0]
    return DraftInput(
        display_id=detail["advisory"]["display_id"],
        ids=tuple(detail["advisory"]["ids"]),
        summary=detail["summary"],
        priority=occurrence["priority"],
        reasons=tuple(occurrence["reasons"]),
        plan=plan,
    )


@router.get("/findings/{finding_id}/drafts", response_model=DraftsOut)
async def get_drafts(finding_id: FindingId, deps: Deps) -> DraftsOut:
    """FR-RW-06 for the most urgent occurrence (the first one)."""
    detail, plans = await finding_with_plans(finding_id, deps)
    if not plans:
        raise NOT_FOUND
    plan = plans[0]
    item = draft_input(detail, plan)
    pull_request = pull_request_draft(item)
    return DraftsOut.model_validate(
        {
            "lockfile": plan.lockfile,
            "issue": issue_draft(item).as_json(),
            "pull_request": pull_request.as_json() if pull_request else None,
        }
    )


@router.get("/health", response_model=Health, tags=["operations"])
async def health() -> Health:
    return Health(status="ok", version=__version__)


@router.get("/ready", response_model=Health, tags=["operations"])
async def ready(deps: Deps) -> Health:
    try:
        ok = await deps.read.ready()
    except Exception as exc:
        raise ProblemError(503, "database_unavailable", "Database not reachable") from exc
    if not ok:
        raise ProblemError(503, "database_unavailable", "Database not reachable")
    return Health(status="ok", version=__version__)
