"""Ports for sign-in (AP-5.5, ADR-0011) and the ownership check of SEC-04 (AP-5.6).

Sign-in uses the GitHub App's user authorization (OAuth web flow). The user token is only
used to read the user's id and login and is then discarded (SEC-05). Whether a repository
belongs to the user is asked at GitHub with the App's own credentials, never taken from the
request (11 section 1, SEC-04).
"""

from dataclasses import dataclass
from typing import Protocol

from gitv.domain.errors import GitvError
from gitv.domain.repository.ref import RepoRef


@dataclass(frozen=True, slots=True)
class GitHubUser:
    github_id: int
    login: str


class LoginFailedError(GitvError):
    """GitHub rejected the code or did not answer (callback, AP-5.5)."""

    code = "login_failed"


class IdentityProvider(Protocol):
    def authorize_url(self, state: str, redirect_uri: str) -> str: ...

    async def identify(self, code: str, redirect_uri: str) -> GitHubUser: ...


class InstallationDirectory(Protocol):
    async def installation_account(self, ref: RepoRef) -> int | None:
        """GitHub id of the account the App installation of ``ref`` belongs to, or None."""
        ...
