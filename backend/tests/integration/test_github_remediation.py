"""Writing GitHub adapter (AP-6.4, 04 Phase 6 Tests: run fails, PR exists, branch exists,
missing rights, workflow missing).

The App does not exist yet (step 31), so the answers are built from GitHub's REST
documentation instead of recorded. No test needs the network.
"""

import json
from datetime import UTC, datetime

import httpx
import pytest
import respx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from gitv.adapters.github.app import GitHubApp, GitHubRemediation, run_title
from gitv.domain.repository.ref import RepoRef
from gitv.ports.remediation_host import (
    AppPermissionMissingError,
    PullRequestExistsError,
    WorkflowInputs,
    WorkflowMissingError,
)
from tests.conftest import FixedClock

API = "https://api.github.com"
REPO = f"{API}/repos/demo/npm"
REF = RepoRef("demo", "npm")
NOW = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)
INPUTS = WorkflowInputs("npm", "lodash", "4.18.0", "gitv/fix-7-abc123", ".")


@pytest.fixture(scope="module")
def pem() -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()


@pytest.fixture
def installed() -> respx.MockRouter:
    with respx.mock(assert_all_called=False) as router:
        router.get(f"{REPO}/installation").respond(200, json={"id": 9, "account": {"id": 1}})
        router.post(f"{API}/app/installations/9/access_tokens").respond(
            201, json={"token": "ghs_installation", "expires_at": "2026-12-12T13:00:00Z"}
        )
        yield router


def _adapter(client: httpx.AsyncClient, pem: str) -> GitHubRemediation:
    return GitHubRemediation(client, GitHubApp(client, "123", pem), FixedClock(NOW))


async def test_dispatch_sends_inputs_with_installation_token(
    installed: respx.MockRouter, pem: str
) -> None:
    route = installed.post(f"{REPO}/actions/workflows/gitv-remediate.yml/dispatches").respond(204)
    async with httpx.AsyncClient() as client:
        await _adapter(client, pem).dispatch_workflow(REF, "main", INPUTS)
    request = route.calls[0].request
    assert request.headers["authorization"] == "Bearer ghs_installation"
    assert json.loads(request.content) == {
        "ref": "main",
        "inputs": {
            "ecosystem": "npm",
            "package": "lodash",
            "version": "4.18.0",
            "branch": "gitv/fix-7-abc123",
            "directory": ".",
        },
    }


@pytest.mark.parametrize("status", [404, 422])
async def test_missing_workflow(installed: respx.MockRouter, pem: str, status: int) -> None:
    installed.post(f"{REPO}/actions/workflows/gitv-remediate.yml/dispatches").respond(
        status, json={"message": "Not Found"}
    )
    async with httpx.AsyncClient() as client:
        with pytest.raises(WorkflowMissingError):
            await _adapter(client, pem).dispatch_workflow(REF, "main", INPUTS)


async def test_missing_rights_is_403(installed: respx.MockRouter, pem: str) -> None:
    installed.post(f"{REPO}/actions/workflows/gitv-remediate.yml/dispatches").respond(
        403, json={"message": "Resource not accessible by integration"}
    )
    async with httpx.AsyncClient() as client:
        with pytest.raises(AppPermissionMissingError):
            await _adapter(client, pem).dispatch_workflow(REF, "main", INPUTS)


async def test_repository_without_installation(pem: str) -> None:
    with respx.mock:
        respx.get(f"{REPO}/installation").respond(404)
        async with httpx.AsyncClient() as client:
            with pytest.raises(AppPermissionMissingError):
                await _adapter(client, pem).branch_exists(REF, "gitv/fix-1")


async def test_branch_exists(installed: respx.MockRouter, pem: str) -> None:
    installed.get(f"{REPO}/branches/gitv%2Ffix-1").respond(200, json={"name": "gitv/fix-1"})
    installed.get(f"{REPO}/branches/gitv%2Ffix-2").respond(404)
    async with httpx.AsyncClient() as client:
        adapter = _adapter(client, pem)
        assert await adapter.branch_exists(REF, "gitv/fix-1") is True
        assert await adapter.branch_exists(REF, "gitv/fix-2") is False


def _run(run_id: int, title: str, status: str, conclusion: str | None) -> dict[str, object]:
    return {
        "id": run_id,
        "name": "gitv remediate",
        "display_title": title,
        "status": status,
        "conclusion": conclusion,
        "html_url": f"https://github.com/demo/npm/actions/runs/{run_id}",
    }


async def test_find_run_by_title_and_failed_run(installed: respx.MockRouter, pem: str) -> None:
    route = installed.get(f"{REPO}/actions/workflows/gitv-remediate.yml/runs").respond(
        200,
        json={
            "workflow_runs": [
                _run(1, run_title("gitv/fix-other"), "completed", "success"),
                _run(2, run_title(INPUTS.branch), "completed", "failure"),
            ]
        },
    )
    async with httpx.AsyncClient() as client:
        run = await _adapter(client, pem).find_workflow_run(REF, INPUTS.branch, NOW)
    assert run is not None
    assert (run.id, run.conclusion) == (2, "failure")
    params = route.calls[0].request.url.params
    assert (params["event"], params["created"]) == ("workflow_dispatch", ">=2026-12-12T12:00:00Z")


async def test_no_run_yet(installed: respx.MockRouter, pem: str) -> None:
    installed.get(f"{REPO}/actions/workflows/gitv-remediate.yml/runs").respond(
        200, json={"workflow_runs": []}
    )
    async with httpx.AsyncClient() as client:
        assert await _adapter(client, pem).find_workflow_run(REF, INPUTS.branch, NOW) is None


PR = {
    "number": 12,
    "html_url": "https://github.com/demo/npm/pull/12",
    "state": "open",
    "merged": False,
    "merged_at": None,
    "merge_commit_sha": None,
    "head": {"sha": "abc123", "ref": "gitv/fix-7-abc123"},
}


async def test_create_pull_request(installed: respx.MockRouter, pem: str) -> None:
    route = installed.post(f"{REPO}/pulls").respond(201, json=PR)
    async with httpx.AsyncClient() as client:
        pr = await _adapter(client, pem).create_pull_request(
            REF, INPUTS.branch, "main", "Update lodash", "body"
        )
    assert (pr.number, pr.head_sha, pr.merged) == (12, "abc123", False)
    sent = json.loads(route.calls[0].request.content)
    assert (sent["head"], sent["base"], sent["maintainer_can_modify"]) == (
        INPUTS.branch,
        "main",
        False,
    )


async def test_pull_request_exists(installed: respx.MockRouter, pem: str) -> None:
    installed.post(f"{REPO}/pulls").respond(
        422,
        json={
            "message": "Validation Failed",
            "errors": [{"message": "A pull request already exists for demo:gitv/fix-7."}],
        },
    )
    async with httpx.AsyncClient() as client:
        with pytest.raises(PullRequestExistsError):
            await _adapter(client, pem).create_pull_request(REF, "gitv/fix-7", "main", "t", "b")


async def test_merged_pull_request(installed: respx.MockRouter, pem: str) -> None:
    merged = {**PR, "state": "closed", "merged": True, "merged_at": "2026-12-12T13:00:00Z"}
    installed.get(f"{REPO}/pulls/12").respond(200, json=merged)
    async with httpx.AsyncClient() as client:
        pr = await _adapter(client, pem).get_pull_request(REF, 12)
    assert (pr.state, pr.merged) == ("closed", True)


async def test_check_runs(installed: respx.MockRouter, pem: str) -> None:
    installed.get(f"{REPO}/commits/abc123/check-runs").respond(
        200,
        json={
            "total_count": 2,
            "check_runs": [
                {
                    "name": "test",
                    "status": "completed",
                    "conclusion": "failure",
                    "html_url": "https://github.com/demo/npm/runs/5",
                },
                {"name": "lint", "status": "in_progress", "conclusion": None, "html_url": None},
            ],
        },
    )
    async with httpx.AsyncClient() as client:
        checks = await _adapter(client, pem).list_check_runs(REF, "abc123")
    assert [(c.name, c.status, c.conclusion) for c in checks] == [
        ("test", "completed", "failure"),
        ("lint", "in_progress", None),
    ]


async def test_installation_is_looked_up_once(installed: respx.MockRouter, pem: str) -> None:
    installed.get(f"{REPO}/branches/x").respond(404)
    async with httpx.AsyncClient() as client:
        adapter = _adapter(client, pem)
        await adapter.branch_exists(REF, "x")
        await adapter.branch_exists(REF, "x")
    assert installed.routes[0].call_count == 1
