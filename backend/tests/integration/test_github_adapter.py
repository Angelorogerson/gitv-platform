"""AP-1.2: GitHub adapter against recorded answers (FR-RC-02, FR-RC-06, FR-RC-07)."""

import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from gitv.adapters.github.client import GitHubRepositoryHost
from gitv.domain.repository.ref import RepoRef
from gitv.ports.repository_host import (
    FileTooLargeError,
    RateLimitedError,
    RepositoryHostUnavailableError,
    RepositoryNotFoundError,
)

RECORDINGS = Path(__file__).parents[1] / "fixtures" / "github"
HELLO = RepoRef("octocat", "Hello-World")
SHA = "7fd1a60b01f91b314f59955a4e4d4e80d8edf11d"


def recording(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((RECORDINGS / f"{name}.json").read_text(encoding="utf-8"))
    return data


def replay(router: respx.Router, name: str) -> respx.Route:
    rec = recording(name)
    response = rec["response"]
    return router.get(rec["request"]["url"]).mock(
        return_value=httpx.Response(
            response["status"], headers=response["headers"], text=response["body"]
        )
    )


@pytest.fixture
async def host() -> AsyncIterator[GitHubRepositoryHost]:
    async with GitHubRepositoryHost.create_client() as client:
        yield GitHubRepositoryHost(client)


def test_recordings_contain_no_authorization() -> None:
    for path in RECORDINGS.glob("*.json"):
        assert "authorization" not in path.read_text(encoding="utf-8").lower(), path.name


@respx.mock(assert_all_called=True)
async def test_reads_repository_branch_tree_and_file(
    respx_mock: respx.Router, host: GitHubRepositoryHost
) -> None:
    for name in ("repo_ok", "branch_ok", "tree_ok", "file_ok"):
        replay(respx_mock, name)
    info = await host.get_repository(HELLO)
    assert (info.default_branch, info.archived, info.private) == ("master", False, False)
    sha = await host.get_head_sha(HELLO, info.default_branch)
    assert sha == SHA
    tree = await host.list_tree(HELLO, sha)
    assert [e.path for e in tree.entries] == ["README"]
    assert (await host.get_file(HELLO, sha, "README", 1000)).startswith(b"Hello World!")


@respx.mock
async def test_fr_rc_02_only_api_github_com_and_version_header(
    respx_mock: respx.Router, host: GitHubRepositoryHost
) -> None:
    route = replay(respx_mock, "repo_ok")
    await host.get_repository(HELLO)
    request = route.calls.last.request
    assert request.url.host == "api.github.com"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    assert "authorization" not in request.headers


@respx.mock
async def test_fr_rc_06_not_found(respx_mock: respx.Router, host: GitHubRepositoryHost) -> None:
    replay(respx_mock, "repo_not_found")
    with pytest.raises(RepositoryNotFoundError) as info:
        await host.get_repository(RepoRef("octocat", "gitv-does-not-exist"))
    assert info.value.code == "not_found_or_private"


@respx.mock
async def test_fr_rc_07_rate_limited_with_reset_time(
    respx_mock: respx.Router, host: GitHubRepositoryHost
) -> None:
    # Constructed from GitHub's documented answer (403, remaining 0).
    respx_mock.get("https://api.github.com/repos/octocat/Hello-World").mock(
        return_value=httpx.Response(
            403,
            headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1781222400"},
            json={"message": "API rate limit exceeded"},
        )
    )
    with pytest.raises(RateLimitedError) as info:
        await host.get_repository(HELLO)
    assert info.value.reset_at is not None
    assert info.value.reset_at.isoformat() == "2026-06-12T00:00:00+00:00"


@respx.mock
async def test_file_larger_than_limit(respx_mock: respx.Router, host: GitHubRepositoryHost) -> None:
    replay(respx_mock, "file_ok")
    with pytest.raises(FileTooLargeError):
        await host.get_file(HELLO, SHA, "README", 5)


@respx.mock
async def test_redirect_within_api_host_is_followed(
    respx_mock: respx.Router, host: GitHubRepositoryHost
) -> None:
    respx_mock.get("https://api.github.com/repos/octocat/Old").mock(
        return_value=httpx.Response(
            301, headers={"location": "https://api.github.com/repositories/1296269"}
        )
    )
    rec = recording("repo_ok")["response"]
    respx_mock.get("https://api.github.com/repositories/1296269").mock(
        return_value=httpx.Response(200, text=rec["body"])
    )
    info = await host.get_repository(RepoRef("octocat", "Old"))
    assert info.ref == HELLO


@respx.mock
async def test_redirect_to_other_host_is_refused(
    respx_mock: respx.Router, host: GitHubRepositoryHost
) -> None:
    respx_mock.get("https://api.github.com/repos/octocat/Hello-World").mock(
        return_value=httpx.Response(302, headers={"location": "https://evil.example/x"})
    )
    with pytest.raises(RepositoryHostUnavailableError):
        await host.get_repository(HELLO)


@respx.mock
async def test_timeout_is_host_unavailable(
    respx_mock: respx.Router, host: GitHubRepositoryHost
) -> None:
    respx_mock.get("https://api.github.com/repos/octocat/Hello-World").mock(
        side_effect=httpx.ConnectTimeout("timeout")
    )
    with pytest.raises(RepositoryHostUnavailableError):
        await host.get_repository(HELLO)


@respx.mock
async def test_path_segments_are_encoded(
    respx_mock: respx.Router, host: GitHubRepositoryHost
) -> None:
    route = respx_mock.get(url__regex=r"https://api\.github\.com/.*").mock(
        return_value=httpx.Response(200, text="x")
    )
    await host.get_file(HELLO, SHA, "dir with space/#odd?.txt", 10)
    assert route.calls.last.request.url.raw_path.startswith(
        b"/repos/octocat/Hello-World/contents/dir%20with%20space/%23odd%3F.txt"
    )
