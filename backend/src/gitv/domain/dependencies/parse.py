"""Dispatch to the parser for a lockfile kind; merge components (FR-DI-11)."""

from collections.abc import Iterable

from gitv.domain.dependencies.models import Component, LockfileKind, Occurrence, ParseResult
from gitv.domain.dependencies.npm_lock import parse_package_lock
from gitv.domain.dependencies.requirements import parse_requirements
from gitv.domain.dependencies.uv_lock import parse_uv_lock

_PARSERS = {
    LockfileKind.PACKAGE_LOCK: parse_package_lock,
    LockfileKind.UV_LOCK: parse_uv_lock,
    LockfileKind.REQUIREMENTS: parse_requirements,
}


def parse_lockfile(kind: LockfileKind, text: str, lockfile: str) -> ParseResult:
    return _PARSERS[kind](text, lockfile)


def unique_components(occurrences: Iterable[Occurrence]) -> list[Component]:
    """Each package version once, in first-seen order; occurrences stay separate."""
    seen: dict[str, Component] = {}
    for occurrence in occurrences:
        seen.setdefault(occurrence.component.purl, occurrence.component)
    return list(seen.values())
