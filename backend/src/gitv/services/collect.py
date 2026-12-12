"""Collect the dependencies of one repository at one commit (FR-RC-03 to FR-RC-05)."""

from dataclasses import dataclass, field

from gitv.domain.dependencies.discovery import MAX_BYTES, discover
from gitv.domain.dependencies.models import Notice, Occurrence
from gitv.domain.dependencies.parse import parse_lockfile
from gitv.domain.repository.ref import RepoRef
from gitv.ports.repository_host import FileTooLargeError, RepositoryHost, RepositoryInfo


@dataclass(slots=True)
class CollectedDependencies:
    repository: RepositoryInfo
    commit_sha: str
    lockfiles: list[str] = field(default_factory=list)
    occurrences: list[Occurrence] = field(default_factory=list)
    notices: list[Notice] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)

    @property
    def no_supported_manifests(self) -> bool:
        return not self.lockfiles


async def resolve_head(host: RepositoryHost, ref: RepoRef) -> tuple[RepositoryInfo, str]:
    """Repository and commit SHA of the default branch at the start of a scan (FR-RC-03)."""
    repository = await host.get_repository(ref)
    return repository, await host.get_head_sha(repository.ref, repository.default_branch)


async def collect_dependencies(host: RepositoryHost, ref: RepoRef) -> CollectedDependencies:
    repository, sha = await resolve_head(host, ref)
    return await collect_at(host, repository, sha)


async def collect_at(
    host: RepositoryHost, repository: RepositoryInfo, sha: str
) -> CollectedDependencies:
    """Read every file at exactly this commit (FR-RC-03)."""
    tree = await host.list_tree(repository.ref, sha)
    found = discover(tree.entries)
    result = CollectedDependencies(
        repository=repository,
        commit_sha=sha,
        notices=list(found.notices),
        unsupported=list(found.unsupported),
    )
    if repository.archived:
        result.notices.append(Notice("archived", repository.ref.full_name))
    if tree.truncated:
        result.notices.append(Notice("tree_truncated", "GitHub returned a partial tree"))
    for lockfile in found.lockfiles:
        try:
            raw = await host.get_file(repository.ref, sha, lockfile.path, MAX_BYTES)
        except FileTooLargeError:
            result.notices.append(Notice("lockfile_too_large", lockfile.path, lockfile.path))
            continue
        parsed = parse_lockfile(lockfile.kind, raw.decode("utf-8", errors="replace"), lockfile.path)
        result.lockfiles.append(lockfile.path)
        result.occurrences.extend(parsed.occurrences)
        result.notices.extend(parsed.notices)
    return result
