"""Group advisories that describe the same vulnerability (FR-VI-03, FR-VI-04)."""

from collections.abc import Iterable
from dataclasses import dataclass

from gitv.domain.advisories.models import Advisory
from gitv.domain.advisories.severity import Severity, assess, highest


@dataclass(frozen=True, slots=True)
class AdvisoryGroup:
    display_id: str
    ids: tuple[str, ...]  # all identifiers of the group, sorted
    advisories: tuple[Advisory, ...]
    severity: Severity


def display_id(ids: Iterable[str]) -> str:
    """CVE first, then GHSA, else the alphabetically smallest identifier."""
    ordered = sorted(ids)
    for prefix in ("CVE-", "GHSA-"):
        for identifier in ordered:
            if identifier.startswith(prefix):
                return identifier
    return ordered[0]


def group_advisories(advisories: Iterable[Advisory]) -> list[AdvisoryGroup]:
    """Union-find over identifiers and aliases, transitive; withdrawn ones are dropped."""
    active = {a.id: a for a in advisories if not a.withdrawn}
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    for advisory in active.values():
        find(advisory.id)
        for alias in advisory.aliases:
            union(advisory.id, alias)

    members: dict[str, list[Advisory]] = {}
    for advisory in active.values():
        members.setdefault(find(advisory.id), []).append(advisory)

    groups: list[AdvisoryGroup] = []
    for root, group in members.items():
        ids = sorted({x for x in parent if find(x) == root})
        group.sort(key=lambda a: a.id)
        groups.append(
            AdvisoryGroup(
                display_id=display_id(ids),
                ids=tuple(ids),
                advisories=tuple(group),
                severity=highest(assess(a) for a in group),
            )
        )
    return sorted(groups, key=lambda g: g.display_id)
