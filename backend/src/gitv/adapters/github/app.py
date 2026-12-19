"""GitHub App: user sign-in (AP-5.5), installation lookups (AP-5.6), writing calls (AP-6.4).

- Sign-in is the App's user authorization (OAuth web flow, ADR-0011). Only two hosts are
  used: ``github.com`` for the authorize page and the code exchange, ``api.github.com`` for
  everything else (SEC-01, extended for sign-in; recorded in 12 as B-18).
- The user token reads ``/user`` once and is dropped (SEC-05).
- App requests are signed with a JWT (RS256, 9 minutes); installation tokens live only in
  memory and are renewed five minutes before they expire (SEC-05).
"""

import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote, urlencode

import httpx
import jwt

from gitv.adapters.github.client import API_VERSION, BASE_URL
from gitv.domain.remediation.verification import CheckResult
from gitv.domain.repository.ref import RepoRef
from gitv.ports.clock import Clock
from gitv.ports.identity import GitHubUser, LoginFailedError
from gitv.ports.remediation_host import (
    WORKFLOW_FILE,
    AppPermissionMissingError,
    PullRequest,
    PullRequestExistsError,
    WorkflowInputs,
    WorkflowMissingError,
    WorkflowRun,
)
from gitv.ports.repository_host import RepositoryHostUnavailableError

WEB_URL = "https://github.com"
JWT_LIFETIME_SECONDS = 9 * 60  # GitHub allows at most 10 minutes
TOKEN_RENEW_BEFORE = timedelta(minutes=5)


def _headers(token: str | None = None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": "gitv",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


class GitHubOAuth:
    """IdentityProvider for the GitHub App's user authorization."""

    def __init__(self, client: httpx.AsyncClient, client_id: str, client_secret: str) -> None:
        self._client = client
        self._client_id = client_id
        self._client_secret = client_secret

    def authorize_url(self, state: str, redirect_uri: str) -> str:
        query = urlencode(
            {"client_id": self._client_id, "redirect_uri": redirect_uri, "state": state}
        )
        return f"{WEB_URL}/login/oauth/authorize?{query}"

    async def identify(self, code: str, redirect_uri: str) -> GitHubUser:
        try:
            exchange = await self._client.post(
                f"{WEB_URL}/login/oauth/access_token",
                data={
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "code": code,
                    "redirect_uri": redirect_uri,
                },
                headers={"Accept": "application/json", "User-Agent": "gitv"},
            )
            token = exchange.json().get("access_token") if exchange.status_code == 200 else None
            if not token:
                raise LoginFailedError("GitHub did not accept the sign-in code")
            user = await self._client.get(f"{BASE_URL}/user", headers=_headers(str(token)))
        except (httpx.HTTPError, ValueError) as exc:
            raise LoginFailedError("GitHub is not reachable") from exc
        if user.status_code != 200:
            raise LoginFailedError("GitHub did not return the user")
        data = user.json()
        return GitHubUser(github_id=int(data["id"]), login=str(data["login"]))


@dataclass(slots=True)
class _Token:
    value: str
    expires_at: datetime


class GitHubApp:
    """App-level requests: who owns an installation, installation tokens."""

    def __init__(self, client: httpx.AsyncClient, app_id: str, private_key: str) -> None:
        self._client = client
        self._app_id = app_id
        self._private_key = private_key
        self._tokens: dict[int, _Token] = {}

    def _jwt(self) -> str:
        now = int(time.time())
        payload = {"iat": now - 60, "exp": now + JWT_LIFETIME_SECONDS, "iss": self._app_id}
        return jwt.encode(payload, self._private_key, algorithm="RS256")

    async def _installation(self, ref: RepoRef) -> dict[str, object] | None:
        path = f"/repos/{quote(ref.owner, safe='')}/{quote(ref.name, safe='')}/installation"
        try:
            response = await self._client.get(f"{BASE_URL}{path}", headers=_headers(self._jwt()))
        except httpx.HTTPError as exc:
            raise RepositoryHostUnavailableError("GitHub is not reachable") from exc
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise RepositoryHostUnavailableError(f"GitHub answered {response.status_code}")
        data: dict[str, object] = response.json()
        return data

    async def installation_account(self, ref: RepoRef) -> int | None:
        data = await self._installation(ref)
        if data is None:
            return None
        account = data.get("account")
        return int(account["id"]) if isinstance(account, dict) else None

    async def installation_id(self, ref: RepoRef) -> int | None:
        data = await self._installation(ref)
        return None if data is None else int(str(data["id"]))

    async def installation_token(self, installation_id: int, now: datetime) -> str:
        cached = self._tokens.get(installation_id)
        if cached and cached.expires_at - TOKEN_RENEW_BEFORE > now:
            return cached.value
        url = f"{BASE_URL}/app/installations/{installation_id}/access_tokens"
        try:
            response = await self._client.post(url, headers=_headers(self._jwt()))
        except httpx.HTTPError as exc:
            raise RepositoryHostUnavailableError("GitHub is not reachable") from exc
        if response.status_code != 201:
            raise RepositoryHostUnavailableError(f"GitHub answered {response.status_code}")
        data = response.json()
        expires = datetime.fromisoformat(str(data["expires_at"]).replace("Z", "+00:00"))
        token = _Token(str(data["token"]), expires.astimezone(UTC))
        self._tokens[installation_id] = token
        return token.value


def _repo_path(ref: RepoRef) -> str:
    return f"{BASE_URL}/repos/{quote(ref.owner, safe='')}/{quote(ref.name, safe='')}"


def _pull_request(data: dict[str, Any]) -> PullRequest:
    return PullRequest(
        number=int(data["number"]),
        url=str(data["html_url"]),
        state=str(data["state"]),
        merged=bool(data.get("merged") or data.get("merged_at")),
        head_sha=str(data["head"]["sha"]),
        merge_commit_sha=data.get("merge_commit_sha"),
    )


def run_title(branch: str) -> str:
    """``run-name`` of gitv-remediate.yml: how GitV finds the run it dispatched.

    A dispatched run reports the default branch as its branch, so the new branch name is
    carried in the title instead (template in ``workflows/gitv-remediate.yml``).
    """
    return f"gitv {branch}"


class GitHubRemediation:
    """Writing calls with the installation token of the target repository (AP-6.4)."""

    def __init__(self, client: httpx.AsyncClient, app: GitHubApp, clock: Clock) -> None:
        self._client = client
        self._app = app
        self._clock = clock
        self._installations: dict[RepoRef, int] = {}

    async def _token(self, ref: RepoRef) -> str:
        installation = self._installations.get(ref)
        if installation is None:
            installation = await self._app.installation_id(ref)
            if installation is None:
                raise AppPermissionMissingError("The GitV App is not installed on this repository")
            self._installations[ref] = installation
        return await self._app.installation_token(installation, self._clock.now())

    async def _send(
        self,
        method: str,
        ref: RepoRef,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> httpx.Response:
        headers = _headers(await self._token(ref))
        try:
            response = await self._client.request(
                method, f"{_repo_path(ref)}{path}", headers=headers, json=json, params=params
            )
        except httpx.HTTPError as exc:
            raise RepositoryHostUnavailableError("GitHub is not reachable") from exc
        if response.status_code == 403:
            raise AppPermissionMissingError(
                "The GitV App lacks a permission for this step (SEC-06)"
            )
        return response

    @staticmethod
    def _unexpected(response: httpx.Response) -> RepositoryHostUnavailableError:
        return RepositoryHostUnavailableError(f"GitHub answered {response.status_code}")

    async def branch_exists(self, ref: RepoRef, branch: str) -> bool:
        response = await self._send("GET", ref, f"/branches/{quote(branch, safe='')}")
        if response.status_code == 200:
            return True
        if response.status_code == 404:
            return False
        raise self._unexpected(response)

    async def dispatch_workflow(self, ref: RepoRef, base: str, inputs: WorkflowInputs) -> None:
        response = await self._send(
            "POST",
            ref,
            f"/actions/workflows/{WORKFLOW_FILE}/dispatches",
            json={"ref": base, "inputs": inputs.as_json()},
        )
        if response.status_code in (200, 204):
            return
        if response.status_code in (404, 422):
            raise WorkflowMissingError(
                f"{WORKFLOW_FILE} with workflow_dispatch is missing in the default branch"
            )
        raise self._unexpected(response)

    async def find_workflow_run(
        self, ref: RepoRef, branch: str, since: datetime
    ) -> WorkflowRun | None:
        created = since.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        response = await self._send(
            "GET",
            ref,
            f"/actions/workflows/{WORKFLOW_FILE}/runs",
            params={"event": "workflow_dispatch", "created": f">={created}", "per_page": "30"},
        )
        if response.status_code == 404:
            raise WorkflowMissingError(f"{WORKFLOW_FILE} is missing in the default branch")
        if response.status_code != 200:
            raise self._unexpected(response)
        title = run_title(branch)
        for run in response.json().get("workflow_runs", []):
            if run.get("display_title") == title or run.get("name") == title:
                return WorkflowRun(
                    id=int(run["id"]),
                    status=str(run["status"]),
                    conclusion=run.get("conclusion"),
                    url=str(run["html_url"]),
                )
        return None

    async def create_pull_request(
        self, ref: RepoRef, head: str, base: str, title: str, body: str
    ) -> PullRequest:
        response = await self._send(
            "POST",
            ref,
            "/pulls",
            json={
                "title": title,
                "head": head,
                "base": base,
                "body": body,
                "maintainer_can_modify": False,
            },
        )
        if response.status_code == 201:
            return _pull_request(response.json())
        if response.status_code == 422 and "already exists" in response.text:
            raise PullRequestExistsError(f"A pull request for {head} already exists")
        raise self._unexpected(response)

    async def get_pull_request(self, ref: RepoRef, number: int) -> PullRequest:
        response = await self._send("GET", ref, f"/pulls/{number}")
        if response.status_code != 200:
            raise self._unexpected(response)
        return _pull_request(response.json())

    async def list_check_runs(self, ref: RepoRef, sha: str) -> tuple[CheckResult, ...]:
        response = await self._send(
            "GET", ref, f"/commits/{quote(sha, safe='')}/check-runs", params={"per_page": "100"}
        )
        if response.status_code != 200:
            raise self._unexpected(response)
        return tuple(
            CheckResult(
                name=str(c["name"]),
                status=str(c["status"]),
                conclusion=c.get("conclusion"),
                url=c.get("html_url"),
            )
            for c in response.json().get("check_runs", [])
        )
