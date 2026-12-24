"""Start and follow an automatic update (AP-6.5, AP-6.6, FR-RW-07, FR-CV-01 to FR-CV-05).

Steps of one attempt (``remediations.step``):

1. ``dispatched``: GitV started ``gitv-remediate.yml`` in the target repository.
2. ``branch_pushed``: the workflow run succeeded, the branch exists.
3. ``pull_request_open``: GitV opened the pull request through the App (finding: Change
   Proposed); the checks of its head commit are read (Validation Running).
4. ``verified_on_branch``: checks passed and a scan of the head commit no longer contains the
   finding (FR-CV-05, conditions 1 and 2).
5. ``merged``: the pull request is merged; a scan of the default branch is requested.
6. ``fixed``: that scan confirms it (condition 3); the finding becomes Fixed with evidence.

``failed`` and ``closed`` end an attempt early; a finding in Validation Running then goes back
to Remediation Planned with the reason (FR-CV-04, OP-22), so a new attempt is possible.
Each refresh moves as far as the facts allow, so one click after a merge can go from step 4
to 5; GitHub is asked at most once per 30 seconds (FR-CV-02).
"""

import posixpath
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from gitv import __version__
from gitv.adapters.postgres.remediations import (
    PostgresRemediations,
    RemediationActiveError,
    RemediationRecord,
)
from gitv.adapters.postgres.states import FindingState, PostgresFindingStates
from gitv.adapters.postgres.store import BRANCH_TRIGGER
from gitv.domain.errors import GitvError
from gitv.domain.remediation.plan import Plan
from gitv.domain.remediation.verification import (
    REFRESH_INTERVAL,
    FixedEvidence,
    Validation,
    Verdict,
    assess_checks,
    evidence_lines,
    failed_checks,
    verdict,
)
from gitv.domain.remediation.workflow import (
    Actor,
    Context,
    Event,
    InvalidTransitionError,
    Measure,
    State,
    ValidationFailure,
    transition,
)
from gitv.domain.repository.ref import RepoRef
from gitv.ports.clock import Clock
from gitv.ports.remediation_host import (
    BranchExistsError,
    PullRequestExistsError,
    RemediationHost,
    WorkflowInputs,
)
from gitv.ports.repository_host import RepositoryHost
from gitv.ports.store import COMPLETED, FINISHED, Store
from gitv.services.state_service import (
    FindingNotFoundError,
    FindingStateService,
    SignedInUser,
    actor_label,
)

RUN_APPEARS_WITHIN = timedelta(minutes=10)
DEFAULT_TRIGGER = "manual"  # the scan after the merge is a normal default-branch scan (10)
SYSTEM = "system"

Step = tuple[RemediationRecord, FindingState] | None


class MeasureNotAutomaticError(GitvError):
    """FR-RW-07: only ``update_direct`` with a candidate version gets an automatic PR."""

    code = "measure_not_automatic"
    status = 422


class MajorUpdateNeedsConfirmationError(GitvError):
    code = "major_update_needs_confirmation"
    status = 422


class RefreshTooSoonError(GitvError):
    code = "refresh_too_soon"
    status = 429


class RemediationNotFoundError(GitvError):
    code = "not_found"
    status = 404


@dataclass(frozen=True, slots=True)
class StartRequest:
    plan: Plan
    before_scan_id: int
    pr_title: str
    pr_body: str
    confirm_major: bool = False


def _required[T](value: T | None) -> T:
    """A field the current step guarantees; missing means the row was changed by hand."""
    if value is None:
        raise RuntimeError("remediation row is missing a field required by its step")
    return value


def branch_name(finding_id: int) -> str:
    """``gitv/fix-{kurzkennung}`` (FR-CV-01): finding id plus six random hex digits."""
    return f"gitv/fix-{finding_id}-{secrets.token_hex(3)}"


class RemediationService:
    def __init__(
        self,
        states: PostgresFindingStates,
        owners: FindingStateService,
        remediations: PostgresRemediations,
        writer: RemediationHost,
        reader: RepositoryHost,
        store: Store,
        clock: Clock,
    ) -> None:
        self._states = states
        self._owners = owners
        self._remediations = remediations
        self._writer = writer
        self._reader = reader
        self._store = store
        self._clock = clock

    async def _owned_finding(self, finding_id: int, user: SignedInUser) -> FindingState:
        finding = await self._states.load(finding_id)
        if finding is None:
            raise FindingNotFoundError("Finding not found")
        await self._owners.ensure_owner(finding, user)
        return finding

    async def _system_transition(
        self, finding: FindingState, event: Event, **ctx: Any
    ) -> FindingState:
        now = self._clock.now()
        change = transition(
            finding.state, event, Context(actor=Actor.SYSTEM, today=now.date(), **ctx)
        )
        await self._states.apply(finding, change, SYSTEM, None, now)
        return FindingState(
            finding.id, finding.repository_id, finding.owner, finding.name, change.new_state
        )

    async def start(
        self, finding_id: int, user: SignedInUser, request: StartRequest
    ) -> RemediationRecord:
        """Checks in this order: finding, owner (403), measure (422), major version (422),
        state (409), no attempt in progress (409), branch free (409); then dispatch."""
        finding = await self._owned_finding(finding_id, user)
        plan = request.plan
        if plan.measure is not Measure.UPDATE_DIRECT or plan.candidate is None:
            raise MeasureNotAutomaticError(
                "Only a direct dependency with a fixed version can be updated automatically"
            )
        if plan.major_update and not request.confirm_major:
            raise MajorUpdateNeedsConfirmationError(
                f"{plan.name} {plan.candidate} is a new major version; confirm to continue"
            )
        if finding.state not in (State.OPEN, State.TRIAGED, State.REMEDIATION_PLANNED):
            raise InvalidTransitionError(finding.state, Event.PLAN, Actor.USER)
        latest = await self._remediations.latest_for_finding(finding_id)
        if latest is not None and not latest.finished:
            raise RemediationActiveError("This finding already has a remediation in progress")
        ref = RepoRef(finding.owner, finding.name)
        base = await self._remediations.default_branch(finding.repository_id)
        branch = branch_name(finding_id)
        if await self._writer.branch_exists(ref, branch):
            raise BranchExistsError(f"Branch {branch} already exists")
        now = self._clock.now()
        if finding.state is not State.REMEDIATION_PLANNED:
            change = transition(
                finding.state,
                Event.PLAN,
                Context(actor=Actor.USER, today=now.date(), measure=Measure.UPDATE_DIRECT),
            )
            await self._states.apply(finding, change, actor_label(user.login), user.user_id, now)
        directory = posixpath.dirname(plan.lockfile) or "."
        await self._writer.dispatch_workflow(
            ref,
            base,
            WorkflowInputs(plan.ecosystem.value, plan.name, plan.candidate, branch, directory),
        )
        return await self._remediations.create(
            {
                "finding_id": finding_id,
                "repository_id": finding.repository_id,
                "user_id": user.user_id,
                "action": plan.measure.value,
                "ecosystem": plan.ecosystem.value,
                "package": plan.name,
                "installed_version": plan.installed,
                "target_version": plan.candidate,
                "major_update": plan.major_update,
                "lockfile": plan.lockfile,
                "base_branch": base,
                "branch": branch,
                "pr_title": request.pr_title,
                "pr_body": request.pr_body,
                "before_scan_id": request.before_scan_id,
                "created_at": now,
            },
            actor_label(user.login),
        )

    async def get(self, remediation_id: int) -> RemediationRecord:
        record = await self._remediations.get(remediation_id)
        if record is None:
            raise RemediationNotFoundError("Remediation not found")
        return record

    async def refresh(self, remediation_id: int, user: SignedInUser) -> RemediationRecord:
        record = await self.get(remediation_id)
        finding = await self._owned_finding(record.finding_id, user)
        if record.finished:
            return record
        now = self._clock.now()
        if not await self._remediations.claim_refresh(record.id, now, REFRESH_INTERVAL):
            raise RefreshTooSoonError("Refreshed less than 30 seconds ago")
        ref = RepoRef(finding.owner, finding.name)
        for _ in range(8):  # each pass moves at most one step
            moved = await self._advance(record, finding, ref)
            if moved is None:
                break
            record, finding = moved
            if record.finished:
                break
        return record

    async def _scan(self, repository_id: int, sha: str, trigger: str) -> int:
        """Scan of one commit; an existing scan of it is reused (FR-RC-06, unique in 10)."""
        existing = await self._store.find_reusable_scan(repository_id, sha, trigger)
        if existing is not None:
            return existing.id
        scan = await self._store.create_scan(
            repository_id, sha, trigger, __version__, self._clock.now()
        )
        return scan.id

    async def _save(self, record: RemediationRecord, **values: Any) -> RemediationRecord:
        return await self._remediations.update(record, SYSTEM, self._clock.now(), **values)

    async def _fail(
        self,
        record: RemediationRecord,
        code: str,
        detail: str,
        url: str | None = None,
        **more: Any,
    ) -> RemediationRecord:
        return await self._save(
            record, step="failed", failure_code=code, failure_detail=detail, failure_url=url, **more
        )

    async def _advance(
        self, record: RemediationRecord, finding: FindingState, ref: RepoRef
    ) -> Step:
        """One step forward, or ``None`` if nothing changed."""
        if record.step == "dispatched":
            return await self._workflow(record, finding, ref)
        if record.step == "branch_pushed":
            return await self._open_pull_request(record, finding, ref)
        if record.step in ("pull_request_open", "verified_on_branch"):
            return await self._follow_pull_request(record, finding, ref)
        if record.step == "merged":
            return await self._confirm_on_default(record, finding)
        return None

    async def _workflow(
        self, record: RemediationRecord, finding: FindingState, ref: RepoRef
    ) -> Step:
        since = record.created_at - timedelta(minutes=1)
        run = await self._writer.find_workflow_run(ref, record.branch, since)
        if run is None:
            if self._clock.now() - record.created_at < RUN_APPEARS_WITHIN:
                return None
            detail = "No run of gitv-remediate.yml appeared within 10 minutes"
            return await self._fail(record, "workflow_not_started", detail), finding
        if run.status != "completed":
            if record.workflow_run_id == run.id:
                return None
            return await self._save(
                record, workflow_run_id=run.id, workflow_run_url=run.url
            ), finding
        if run.conclusion != "success":
            failed = await self._fail(
                record,
                "workflow_failed",
                f"The update workflow ended with {run.conclusion}",
                run.url,
                workflow_run_id=run.id,
                workflow_run_url=run.url,
            )
            return failed, finding
        pushed = await self._save(
            record, step="branch_pushed", workflow_run_id=run.id, workflow_run_url=run.url
        )
        return pushed, finding

    async def _open_pull_request(
        self, record: RemediationRecord, finding: FindingState, ref: RepoRef
    ) -> Step:
        try:
            pr = await self._writer.create_pull_request(
                ref, record.branch, record.base_branch, record.pr_title, record.pr_body
            )
        except PullRequestExistsError as exc:
            return await self._fail(record, exc.code, str(exc)), finding
        if finding.state is State.REMEDIATION_PLANNED:
            finding = await self._system_transition(
                finding, Event.LINK_PULL_REQUEST, pull_request=pr.number
            )
        opened = await self._save(
            record,
            step="pull_request_open",
            pr_number=pr.number,
            pr_url=pr.url,
            head_sha=pr.head_sha,
            checks_since=self._clock.now(),
            validation=Validation.PENDING.value,
        )
        return opened, finding

    async def _follow_pull_request(
        self, record: RemediationRecord, finding: FindingState, ref: RepoRef
    ) -> Step:
        pr = await self._writer.get_pull_request(ref, _required(record.pr_number))
        if pr.state == "closed" and not pr.merged:
            if finding.state in (State.CHANGE_PROPOSED, State.VALIDATION_RUNNING):  # OP-22
                finding = await self._system_transition(finding, Event.PULL_REQUEST_CLOSED)
            detail = "The pull request was closed without merging"
            return await self._save(record, step="closed", failure_detail=detail), finding
        if pr.head_sha != record.head_sha:  # new commits: assess again from scratch
            reset = await self._save(
                record,
                step="pull_request_open",
                head_sha=pr.head_sha,
                checks_since=self._clock.now(),
                validation=Validation.PENDING.value,
                checks=[],
                branch_scan_id=None,
            )
            return reset, finding
        if record.step == "verified_on_branch":
            if not pr.merged:
                return None
            sha = await self._reader.get_head_sha(ref, record.base_branch)
            scan_id = await self._scan(record.repository_id, sha, DEFAULT_TRIGGER)
            return await self._save(record, step="merged", after_scan_id=scan_id), finding
        return await self._checks(record, finding, ref)

    async def _checks(self, record: RemediationRecord, finding: FindingState, ref: RepoRef) -> Step:
        head_sha = _required(record.head_sha)
        now = self._clock.now()
        checks = await self._writer.list_check_runs(ref, head_sha)
        assessment = assess_checks(checks, _required(record.checks_since), now)
        stored = [
            {"name": c.name, "status": c.status, "conclusion": c.conclusion, "url": c.url}
            for c in checks
        ]
        if finding.state is State.CHANGE_PROPOSED and (
            checks or assessment is not Validation.PENDING
        ):
            finding = await self._system_transition(finding, Event.CHECKS_STARTED)
        if assessment in (Validation.FAILED, Validation.NO_CHECKS):
            bad = failed_checks(checks)
            if finding.state is State.VALIDATION_RUNNING:
                finding = await self._system_transition(
                    finding,
                    Event.VALIDATION_FAILED,
                    failure=ValidationFailure(assessment.value),
                    failed_checks=tuple(c.name for c in bad),
                )
            if bad:
                code, detail = "checks_failed", "Checks failed: " + ", ".join(c.name for c in bad)
            else:
                code, detail = "no_checks", "No check ran within 10 minutes"
            failed = await self._fail(
                record,
                code,
                detail,
                bad[0].url if bad else record.pr_url,
                checks=stored,
                validation=assessment.value,
            )
            return failed, finding
        if assessment is Validation.PENDING:
            if stored == record.checks and record.validation == assessment.value:
                return None
            return await self._save(record, checks=stored, validation=assessment.value), finding
        # passed: FR-CV-05 condition 2 needs a scan of exactly this commit
        if record.branch_scan_id is None:
            scan_id = await self._scan(record.repository_id, head_sha, BRANCH_TRIGGER)
            saved = await self._save(
                record, checks=stored, validation=assessment.value, branch_scan_id=scan_id
            )
            return saved, finding
        scan_state = await self._remediations.scan_state(record.branch_scan_id)
        if scan_state.status != FINISHED:
            return None
        if scan_state.outcome != COMPLETED:
            detail = f"The scan of the branch ended with {scan_state.outcome}"
            finding = await self._back_to_planned(finding, ValidationFailure.SCAN_FAILED)
            return await self._fail(record, "branch_scan_failed", detail), finding
        evidence = FixedEvidence(
            validation=Validation.PASSED,
            head_sha=record.head_sha,
            branch_scan_id=record.branch_scan_id,
            finding_on_branch=await self._remediations.scan_has_finding(
                record.branch_scan_id, record.finding_id
            ),
        )
        if verdict(evidence) is Verdict.NOT_YET:
            detail = "The scan of the pull request commit still contains the finding"
            finding = await self._back_to_planned(finding, ValidationFailure.NOT_RESOLVED)
            return await self._fail(record, "not_resolved_on_branch", detail), finding
        return await self._save(record, step="verified_on_branch", checks=stored), finding

    async def _back_to_planned(
        self, finding: FindingState, failure: ValidationFailure
    ) -> FindingState:
        """OP-22: an attempt that ends during validation must not leave the finding stuck."""
        if finding.state is not State.VALIDATION_RUNNING:
            return finding
        return await self._system_transition(finding, Event.VALIDATION_FAILED, failure=failure)

    async def _confirm_on_default(self, record: RemediationRecord, finding: FindingState) -> Step:
        after_scan_id = _required(record.after_scan_id)
        scan_state = await self._remediations.scan_state(after_scan_id)
        if scan_state.status != FINISHED:
            return None
        if scan_state.outcome != COMPLETED:
            detail = f"The scan of the default branch ended with {scan_state.outcome}"
            finding = await self._back_to_planned(finding, ValidationFailure.SCAN_FAILED)
            return await self._fail(record, "default_scan_failed", detail), finding
        evidence = FixedEvidence(
            validation=Validation.PASSED,
            head_sha=record.head_sha,
            branch_scan_id=record.branch_scan_id,
            finding_on_branch=False,
            merged=True,
            default_scan_id=after_scan_id,
            finding_on_default=await self._remediations.scan_has_finding(
                after_scan_id, record.finding_id
            ),
        )
        if verdict(evidence) is not Verdict.FIXED:
            detail = "The scan of the default branch still contains the finding"
            finding = await self._back_to_planned(finding, ValidationFailure.NOT_RESOLVED)
            return await self._fail(record, "not_resolved_on_default", detail), finding
        if finding.state is State.VALIDATION_RUNNING:
            finding = await self._system_transition(
                finding, Event.VERIFIED, evidence=evidence_lines(evidence)
            )
        return await self._save(record, step="fixed"), finding
