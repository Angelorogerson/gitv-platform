"""Port to a source code host (AP-1.2). Only GitHub is implemented."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from gitv.domain.dependencies.discovery import TreeEntry
from gitv.domain.errors import GitvError
from gitv.domain.repository.ref import RepoRef


@dataclass(frozen=True, slots=True)
class RepositoryInfo:
    ref: RepoRef  # canonical spelling as returned by the host
    default_branch: str
    archived: bool
    private: bool


@dataclass(frozen=True, slots=True)
class Tree:
    entries: list[TreeEntry]
    truncated: bool  # the host did not return the whole tree


class RepositoryNotFoundError(GitvError):
    """Missing, private or not accessible (FR-RC-06)."""

    code = "not_found_or_private"


class RateLimitedError(GitvError):
    """The host's request quota is exhausted (FR-RC-07)."""

    code = "rate_limited"

    def __init__(self, message: str, reset_at: datetime | None) -> None:
        super().__init__(message)
        self.reset_at = reset_at


class FileTooLargeError(GitvError):
    """The file exceeds the size limit; reported as a notice (FR-RC-04)."""

    code = "lockfile_too_large"


class RepositoryHostUnavailableError(GitvError):
    """Network error, timeout or unexpected answer from the host."""

    code = "repository_host_unavailable"


class RepositoryHost(Protocol):
    async def get_repository(self, ref: RepoRef) -> RepositoryInfo: ...

    async def get_head_sha(self, ref: RepoRef, branch: str) -> str: ...

    async def list_tree(self, ref: RepoRef, sha: str) -> Tree: ...

    async def get_file(self, ref: RepoRef, sha: str, path: str, max_bytes: int) -> bytes: ...
