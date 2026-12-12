"""Corrected version of a finding (FR-VI-06)."""

from collections.abc import Callable, Iterable

from packaging.version import InvalidVersion, Version

from gitv.domain.advisories.models import Advisory
from gitv.domain.dependencies.models import Ecosystem
from gitv.domain.dependencies.normalize import normalize_name

_SEMVER_CORE = 3
SemverKey = tuple[int, int, int, int, tuple[tuple[int, int, str], ...]]


def semver_key(version: str) -> SemverKey | None:
    """SemVer 2.0.0 precedence; build metadata is ignored."""
    core, _, prerelease = version.split("+", 1)[0].partition("-")
    parts = core.split(".")
    if len(parts) != _SEMVER_CORE or not all(p.isdigit() for p in parts):
        return None
    pre = tuple(
        (0, int(p), "") if p.isdigit() else (1, 0, p) for p in prerelease.split(".") if prerelease
    )
    major, minor, patch = (int(p) for p in parts)
    return (major, minor, patch, 0 if prerelease else 1, pre)


def _pep440(version: str) -> Version | None:
    try:
        return Version(version)
    except InvalidVersion:
        return None


def _smallest_above[K: (SemverKey, Version)](
    values: Iterable[str], installed: str, key: Callable[[str], K | None]
) -> str | None:
    current = key(installed)
    if current is None:
        return None
    above: list[tuple[K, str]] = []
    for value in values:
        candidate = key(value)
        if candidate is not None and candidate > current:
            above.append((candidate, value))
    return min(above, key=lambda pair: pair[0])[1] if above else None


def fixed_version(
    advisories: Iterable[Advisory], ecosystem: Ecosystem, name: str, installed: str
) -> str | None:
    """Smallest `fixed` version greater than the installed one, or None (fix_available false)."""
    wanted = normalize_name(ecosystem, name)
    fixed = [
        value
        for advisory in advisories
        for affected in advisory.affected
        if affected.ecosystem == ecosystem.value
        and normalize_name(ecosystem, affected.name) == wanted
        for version_range in affected.ranges
        if version_range.type != "GIT"
        for kind, value in version_range.events
        if kind == "fixed"
    ]
    if ecosystem is Ecosystem.NPM:
        return _smallest_above(fixed, installed, semver_key)
    return _smallest_above(fixed, installed, _pep440)
