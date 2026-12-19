"""Writing to a target repository through the GitV App (AP-6.4, FR-CV-01, FR-CV-02).

Every call works with an installation token of the repository's installation; nothing uses a
personal token (ADR-0013). The adapter maps GitHub's answers to the errors below so that the
service and the API never see status codes of GitHub.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from gitv.domain.errors import GitvError
from gitv.domain.remediation.verification import CheckResult
from gitv.domain.repository.ref import RepoRef

WORKFLOW_FILE = "gitv-remediate.yml"


class BranchExistsError(GitvError):
    code = "branch_exists"
    status = 409


class PullRequestExistsError(GitvError):
    code = "pull_request_exists"
    status = 409


class WorkflowMissingError(GitvError):
    """``gitv-remediate.yml`` is not in the default branch of the target repository."""

    code = "workflow_missing"
    status = 409


class AppPermissionMissingError(GitvError):
    """The installation lacks a permission of SEC-06 (for example Actions: write)."""

    code = "app_permission_missing"
    status = 403


@dataclass(frozen=True, slots=True)
class WorkflowInputs:
    """Inputs of ``gitv-remediate.yml`` (FR-CV-01). The workflow validates them again."""

    ecosystem: str  # npm or PyPI
    package: str
    version: str
    branch: str
    directory: str  # folder of the lockfile, "." for the root

    def as_json(self) -> dict[str, str]:
        return {
            "ecosystem": self.ecosystem,
            "package": self.package,
            "version": self.version,
            "branch": self.branch,
            "directory": self.directory,
        }


@dataclass(frozen=True, slots=True)
class WorkflowRun:
    id: int
    status: str  # queued, in_progress, completed
    conclusion: str | None
    url: str


@dataclass(frozen=True, slots=True)
class PullRequest:
    number: int
    url: str
    state: str  # open or closed
    merged: bool
    head_sha: str
    merge_commit_sha: str | None = None


class RemediationHost(Protocol):
    async def branch_exists(self, ref: RepoRef, branch: str) -> bool: ...

    async def dispatch_workflow(self, ref: RepoRef, base: str, inputs: WorkflowInputs) -> None: ...

    async def find_workflow_run(
        self, ref: RepoRef, branch: str, since: datetime
    ) -> WorkflowRun | None: ...

    async def create_pull_request(
        self, ref: RepoRef, head: str, base: str, title: str, body: str
    ) -> PullRequest: ...

    async def get_pull_request(self, ref: RepoRef, number: int) -> PullRequest: ...

    async def list_check_runs(self, ref: RepoRef, sha: str) -> tuple[CheckResult, ...]: ...
