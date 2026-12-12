"""Find supported lockfiles in a repository tree (FR-RC-04, FR-RC-05, FR-DI-12)."""

from dataclasses import dataclass, field
from posixpath import basename, dirname

from gitv.domain.dependencies.models import LockfileKind, Notice

MAX_LOCKFILES = 20
MAX_BYTES = 5 * 1024 * 1024
SKIPPED_DIRS = frozenset({"node_modules", "vendor", ".venv"})
UNSUPPORTED = frozenset(
    {
        "yarn.lock",
        "pnpm-lock.yaml",
        "npm-shrinkwrap.json",
        "bun.lockb",
        "bun.lock",
        "poetry.lock",
        "Pipfile.lock",
        "pdm.lock",
        "Gemfile.lock",
        "Cargo.lock",
        "go.sum",
        "composer.lock",
    }
)
_KINDS = {kind.value: kind for kind in LockfileKind}


@dataclass(frozen=True, slots=True)
class TreeEntry:
    path: str
    size: int


@dataclass(frozen=True, slots=True)
class LockfileRef:
    path: str
    kind: LockfileKind
    size: int


@dataclass(slots=True)
class DiscoveryResult:
    lockfiles: list[LockfileRef] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    notices: list[Notice] = field(default_factory=list)

    @property
    def no_supported_manifests(self) -> bool:  # FR-RC-05
        return not self.lockfiles


def discover(entries: list[TreeEntry]) -> DiscoveryResult:
    result = DiscoveryResult()
    candidates: list[LockfileRef] = []
    for entry in sorted(entries, key=lambda e: e.path):
        if SKIPPED_DIRS.intersection(entry.path.split("/")[:-1]):
            continue
        name = basename(entry.path)
        if name in UNSUPPORTED:
            result.unsupported.append(entry.path)
        elif name in _KINDS:
            candidates.append(LockfileRef(entry.path, _KINDS[name], entry.size))

    uv_dirs = {dirname(c.path) for c in candidates if c.kind is LockfileKind.UV_LOCK}
    for candidate in candidates:
        if candidate.kind is LockfileKind.REQUIREMENTS and dirname(candidate.path) in uv_dirs:
            result.notices.append(Notice("superseded_by_uv_lock", candidate.path, candidate.path))
        elif candidate.size > MAX_BYTES:
            result.notices.append(Notice("lockfile_too_large", candidate.path, candidate.path))
        elif len(result.lockfiles) >= MAX_LOCKFILES:
            result.notices.append(Notice("too_many_lockfiles", candidate.path, candidate.path))
        else:
            result.lockfiles.append(candidate)
    return result
