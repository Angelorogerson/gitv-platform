"""Update candidate and remediation plan (FR-RW-03 to FR-RW-05, AP-5.2).

A plan is made for one package version in one lockfile. Its input are the findings of that
package with their corrected versions (FR-VI-06); nothing is read from GitHub or OSV here.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from packaging.version import InvalidVersion, Version

from gitv.domain.advisories.fixed import semver_key
from gitv.domain.dependencies.models import Ecosystem, LockfileKind
from gitv.domain.remediation.workflow import Measure


@dataclass(frozen=True, slots=True)
class PlanFinding:
    display_id: str
    fixed_version: str | None  # None: no fix available


@dataclass(frozen=True, slots=True)
class PlanInput:
    ecosystem: Ecosystem
    name: str
    installed: str
    lockfile: str
    direct: bool
    path: tuple[str, ...]  # from the project to the package; () = unknown
    findings: tuple[PlanFinding, ...]


@dataclass(frozen=True, slots=True)
class Plan:
    """FR-RW-05: everything needed to act on one package."""

    ecosystem: Ecosystem
    name: str
    installed: str
    lockfile: str
    candidate: str | None
    major_update: bool
    measure: Measure
    parent: str | None  # update_parent only: the package that pulls this one in
    resolved: tuple[str, ...]
    unresolved: tuple[str, ...]
    path: tuple[str, ...]
    command: str | None

    def as_json(self) -> dict[str, Any]:
        return {
            "ecosystem": self.ecosystem.value,
            "package": self.name,
            "installed": self.installed,
            "lockfile": self.lockfile,
            "candidate": self.candidate,
            "major_update": self.major_update,
            "measure": self.measure.value,
            "parent": self.parent,
            "resolved": list(self.resolved),
            "unresolved": list(self.unresolved),
            "path": list(self.path),
            "command": self.command,
        }


def _pep440(version: str) -> Version | None:
    try:
        return Version(version)
    except InvalidVersion:
        return None


def _major(ecosystem: Ecosystem, version: str) -> int | None:
    if ecosystem is Ecosystem.NPM:
        key = semver_key(version)
        return key[0] if key else None
    parsed = _pep440(version)
    return parsed.release[0] if parsed else None


def update_candidate(ecosystem: Ecosystem, fixed_versions: Sequence[str]) -> str | None:
    """FR-RW-03: the smallest version that is at least every corrected version, i.e. the
    largest of them. Versions that cannot be read are ignored."""
    best: tuple[Any, str] | None = None
    for value in fixed_versions:
        key: Any = semver_key(value) if ecosystem is Ecosystem.NPM else _pep440(value)
        if key is not None and (best is None or key > best[0]):
            best = (key, value)
    return best[1] if best else None


def is_major_update(ecosystem: Ecosystem, installed: str, candidate: str) -> bool:
    """FR-RW-03: the candidate lies in a higher major version than the installed one."""
    old, new = _major(ecosystem, installed), _major(ecosystem, candidate)
    return old is not None and new is not None and new > old


def _command(item: PlanInput, measure: Measure, candidate: str | None) -> str | None:
    """A command to reproduce or carry out the step (FR-RW-05)."""
    if measure is Measure.NO_FIX_MONITOR or candidate is None:
        return None
    name = item.name
    if item.lockfile.endswith(LockfileKind.PACKAGE_LOCK.value):
        return (
            f"npm install {name}@{candidate}"
            if measure is Measure.UPDATE_DIRECT
            else f"npm ls {name}"
        )
    if item.lockfile.endswith(LockfileKind.UV_LOCK.value):
        return f"uv lock --upgrade-package {name}=={candidate}"
    return f"pip install {name}=={candidate}"


def make_plan(item: PlanInput) -> Plan:
    with_fix = [f for f in item.findings if f.fixed_version is not None]
    candidate = update_candidate(
        item.ecosystem, [f.fixed_version for f in with_fix if f.fixed_version]
    )
    resolved = tuple(f.display_id for f in with_fix) if candidate else ()
    unresolved = tuple(f.display_id for f in item.findings if f.display_id not in resolved)
    parent: str | None = None
    if candidate is None:
        measure = Measure.NO_FIX_MONITOR  # FR-RW-04, AK-09.3
    elif item.direct:
        measure = Measure.UPDATE_DIRECT
    else:
        measure = Measure.UPDATE_PARENT  # AK-09.4: only text, no automatic pull request
        parent = item.path[-2] if len(item.path) >= 2 else None
    return Plan(
        ecosystem=item.ecosystem,
        name=item.name,
        installed=item.installed,
        lockfile=item.lockfile,
        candidate=candidate,
        major_update=candidate is not None
        and is_major_update(item.ecosystem, item.installed, candidate),
        measure=measure,
        parent=parent,
        resolved=resolved,
        unresolved=unresolved,
        path=item.path,
        command=_command(item, measure, candidate),
    )
