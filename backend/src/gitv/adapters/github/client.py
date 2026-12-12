"""Read-only GitHub REST adapter (AP-1.2, FR-RC-02, FR-RC-06, FR-RC-07).

The host is fixed. User input reaches this module only as a validated RepoRef and
is put into fixed paths with percent-encoding. Redirects are followed only within
api.github.com (renamed repositories answer with 301).
"""

from datetime import UTC, datetime
from urllib.parse import quote, urlsplit

import httpx

from gitv.domain.dependencies.discovery import TreeEntry
from gitv.domain.repository.ref import RepoRef
from gitv.ports.repository_host import (
    FileTooLargeError,
    RateLimitedError,
    RepositoryHostUnavailableError,
    RepositoryInfo,
    RepositoryNotFoundError,
    Tree,
)

API_HOST = "api.github.com"
BASE_URL = f"https://{API_HOST}"
API_VERSION = "2022-11-28"
TIMEOUT_SECONDS = 10.0
_MAX_REDIRECTS = 2


def _segment(value: str) -> str:
    return quote(value, safe="")


class GitHubRepositoryHost:
    def __init__(self, client: httpx.AsyncClient, token: str | None = None) -> None:
        self._client = client
        self._headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "gitv",
        }
        if token:
            self._headers["Authorization"] = f"Bearer {token}"

    @staticmethod
    def create_client() -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=TIMEOUT_SECONDS, follow_redirects=False)

    def _repo_path(self, ref: RepoRef) -> str:
        return f"/repos/{_segment(ref.owner)}/{_segment(ref.name)}"

    async def _get(
        self, path: str, params: dict[str, str] | None = None, accept: str | None = None
    ) -> httpx.Response:
        url = f"{BASE_URL}{path}"
        headers = dict(self._headers)
        if accept:
            headers["Accept"] = accept
        for _ in range(_MAX_REDIRECTS + 1):
            try:
                response = await self._client.get(url, params=params, headers=headers)
            except httpx.HTTPError as exc:
                raise RepositoryHostUnavailableError("GitHub is not reachable") from exc
            if response.status_code in (301, 302, 307, 308):
                location = response.headers.get("location", "")
                target = urlsplit(location)
                if target.scheme != "https" or target.hostname != API_HOST:
                    raise RepositoryHostUnavailableError("redirect to another host refused")
                url, params = location, None
                continue
            self._raise_for_status(response)
            return response
        raise RepositoryHostUnavailableError("too many redirects")

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        status = response.status_code
        if status < 400:
            return
        remaining = response.headers.get("x-ratelimit-remaining")
        if status == 429 or (
            status == 403 and (remaining == "0" or "retry-after" in response.headers)
        ):
            reset = response.headers.get("x-ratelimit-reset")
            reset_at = (
                datetime.fromtimestamp(int(reset), UTC) if reset and reset.isdigit() else None
            )
            raise RateLimitedError("GitHub rate limit exhausted", reset_at)
        if status in (403, 404, 451):
            raise RepositoryNotFoundError("Repository not found or not public")
        raise RepositoryHostUnavailableError(f"GitHub answered {status}")

    async def get_repository(self, ref: RepoRef) -> RepositoryInfo:
        data = (await self._get(self._repo_path(ref))).json()
        owner, _, name = str(data["full_name"]).partition("/")
        return RepositoryInfo(
            ref=RepoRef(owner=owner, name=name),
            default_branch=str(data["default_branch"]),
            archived=bool(data.get("archived", False)),
            private=bool(data.get("private", False)),
        )

    async def get_head_sha(self, ref: RepoRef, branch: str) -> str:
        path = f"{self._repo_path(ref)}/branches/{_segment(branch)}"
        return str((await self._get(path)).json()["commit"]["sha"])

    async def list_tree(self, ref: RepoRef, sha: str) -> Tree:
        path = f"{self._repo_path(ref)}/git/trees/{_segment(sha)}"
        data = (await self._get(path, params={"recursive": "1"})).json()
        entries = [
            TreeEntry(path=str(item["path"]), size=int(item.get("size", 0)))
            for item in data.get("tree", [])
            if item.get("type") == "blob"
        ]
        return Tree(entries=entries, truncated=bool(data.get("truncated", False)))

    async def get_file(self, ref: RepoRef, sha: str, path: str, max_bytes: int) -> bytes:
        url_path = f"{self._repo_path(ref)}/contents/{quote(path, safe='/')}"
        response = await self._get(
            url_path, params={"ref": sha}, accept="application/vnd.github.raw+json"
        )
        if len(response.content) > max_bytes:
            raise FileTooLargeError(path)
        return response.content
