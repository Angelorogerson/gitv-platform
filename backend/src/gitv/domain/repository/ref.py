"""Repository reference and URL validation (FR-RC-01, FR-RC-02, OP-19).

The user's input is never used as a URL. Only the validated owner and repository
name leave this module; adapters put them into fixed API paths.
"""

import re
from dataclasses import dataclass

from gitv.domain.errors import GitvError

# Whole-string match (\Z, not $: $ would also match before a trailing newline).
_SEGMENT = r"[A-Za-z0-9_.-]+"
_URL = re.compile(rf"https://github\.com/(?P<owner>{_SEGMENT})/(?P<name>{_SEGMENT})/?\Z")
_GIT_SUFFIX = ".git"
_FORBIDDEN_NAMES = frozenset({".", ".."})
_MAX_LENGTH = 100
_EXPECTED_FORM = "Expected https://github.com/{owner}/{repo}"


class InvalidRepositoryUrlError(GitvError):
    """The input does not match https://github.com/{owner}/{repo}."""

    code = "invalid_repository_url"


@dataclass(frozen=True, slots=True)
class RepoRef:
    """A validated GitHub repository: owner and name only, never a URL."""

    owner: str
    name: str

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"

    def __str__(self) -> str:
        return self.full_name


def parse_repo_url(url: str) -> RepoRef:
    """Validate a repository URL and return its reference.

    Raises InvalidRepositoryUrlError for anything that is not exactly
    https://github.com/{owner}/{repo}, optionally with ".git" and/or "/".
    The error message never echoes the input (SEC-08, SEC-18).
    """
    match = _URL.match(url)
    if match is None:
        raise InvalidRepositoryUrlError(_EXPECTED_FORM)
    owner = match.group("owner")
    name = match.group("name")
    # The segment pattern allows ".", so "demo.git" matches as a whole; strip once.
    # ".git" alone leaves an empty name, which the length check rejects.
    if name.endswith(_GIT_SUFFIX):
        name = name[: -len(_GIT_SUFFIX)]
    for part in (owner, name):
        if part in _FORBIDDEN_NAMES or not 1 <= len(part) <= _MAX_LENGTH:
            raise InvalidRepositoryUrlError(_EXPECTED_FORM)
    return RepoRef(owner=owner, name=name)
