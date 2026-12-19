"""Remediation host in memory (tests, development with GITV_FAKE_LOGIN).

Behaves like a target repository whose workflow always succeeds and whose CI passes,
unless a test changes the fields. ``on_dispatch`` lets a test change the folder of
``FolderRepositoryHost`` so that the "branch" no longer contains the vulnerable version.
"""

import hashlib
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from gitv.domain.remediation.verification import CheckResult
from gitv.domain.repository.ref import RepoRef
from gitv.ports.remediation_host import (
    PullRequest,
    PullRequestExistsError,
    WorkflowInputs,
    WorkflowMissingError,
    WorkflowRun,
)

FAKE_URL = "https://github.invalid"


class FakeRemediationHost:
    def __init__(self) -> None:
        self.workflow_present = True
        self.run_conclusion: str | None = "success"  # None: the run is still in progress
        self.run_visible = True
        self.dispatched: list[tuple[RepoRef, str, WorkflowInputs]] = []
        self.branches: set[str] = set()
        self.pull_requests: dict[int, PullRequest] = {}
        self.existing_pull_requests: set[str] = set()
        self.checks: tuple[CheckResult, ...] = (
            CheckResult("test", "completed", "success", f"{FAKE_URL}/checks/1"),
        )
        self.on_dispatch: Callable[[WorkflowInputs], None] | None = None
        self.texts: dict[int, tuple[str, str]] = {}

    async def branch_exists(self, ref: RepoRef, branch: str) -> bool:
        return branch in self.branches

    async def dispatch_workflow(self, ref: RepoRef, base: str, inputs: WorkflowInputs) -> None:
        if not self.workflow_present:
            raise WorkflowMissingError("gitv-remediate.yml is missing in the default branch")
        self.dispatched.append((ref, base, inputs))
        if self.on_dispatch is not None:
            self.on_dispatch(inputs)

    async def find_workflow_run(
        self, ref: RepoRef, branch: str, since: datetime
    ) -> WorkflowRun | None:
        if not self.run_visible:
            return None
        for index, (_, _, inputs) in enumerate(self.dispatched, start=1):
            if inputs.branch == branch:
                done = self.run_conclusion is not None
                if done and self.run_conclusion == "success":
                    self.branches.add(branch)
                return WorkflowRun(
                    id=index,
                    status="completed" if done else "in_progress",
                    conclusion=self.run_conclusion,
                    url=f"{FAKE_URL}/runs/{index}",
                )
        return None

    async def create_pull_request(
        self, ref: RepoRef, head: str, base: str, title: str, body: str
    ) -> PullRequest:
        if head in self.existing_pull_requests:
            raise PullRequestExistsError(f"A pull request for {head} already exists")
        number = 100 + len(self.pull_requests) + 1
        sha = hashlib.sha1(head.encode(), usedforsecurity=False).hexdigest()
        pr = PullRequest(number, f"{FAKE_URL}/pull/{number}", "open", False, sha)
        self.pull_requests[number] = pr
        self.texts[number] = (title, body)
        return pr

    async def get_pull_request(self, ref: RepoRef, number: int) -> PullRequest:
        return self.pull_requests[number]

    async def list_check_runs(self, ref: RepoRef, sha: str) -> tuple[CheckResult, ...]:
        return self.checks

    def merge(self, number: int) -> None:
        self.pull_requests[number] = replace(
            self.pull_requests[number], state="closed", merged=True
        )

    def close(self, number: int) -> None:
        self.pull_requests[number] = replace(self.pull_requests[number], state="closed")

    def push(self, number: int, sha: str) -> None:
        self.pull_requests[number] = replace(self.pull_requests[number], head_sha=sha)
