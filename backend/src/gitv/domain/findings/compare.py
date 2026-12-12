"""Compare two scans of one repository (FR-CV-06, FR-VI-08 renamed findings)."""

from collections.abc import Iterable
from dataclasses import dataclass, field

from gitv.domain.findings.detect import FindingKey


@dataclass(frozen=True, slots=True)
class FindingSnapshot:
    key: FindingKey
    ids: frozenset[str]


@dataclass(frozen=True, slots=True)
class PackageChange:
    ecosystem: str
    name: str
    old_versions: tuple[str, ...]
    new_versions: tuple[str, ...]


@dataclass(slots=True)
class Comparison:
    fixed: list[FindingSnapshot] = field(default_factory=list)
    new: list[FindingSnapshot] = field(default_factory=list)
    unchanged: list[FindingSnapshot] = field(default_factory=list)
    renamed: list[tuple[FindingSnapshot, FindingSnapshot]] = field(default_factory=list)
    changed_packages: list[PackageChange] = field(default_factory=list)


def compare_scans(
    before: Iterable[FindingSnapshot],
    after: Iterable[FindingSnapshot],
    before_packages: Iterable[tuple[str, str, str]] = (),
    after_packages: Iterable[tuple[str, str, str]] = (),
) -> Comparison:
    """Packages are (ecosystem, name, version)."""
    old = {f.key: f for f in before}
    new = {f.key: f for f in after}
    result = Comparison(unchanged=[new[k] for k in sorted(new.keys() & old.keys(), key=_order)])
    gone = [old[k] for k in sorted(old.keys() - new.keys(), key=_order)]
    added = [new[k] for k in sorted(new.keys() - old.keys(), key=_order)]
    for previous in gone:
        partner = next(
            (
                a
                for a in added
                if a.key.ecosystem == previous.key.ecosystem
                and a.key.package_name == previous.key.package_name
                and a.ids & previous.ids
            ),
            None,
        )
        if partner is None:
            result.fixed.append(previous)
        else:
            added.remove(partner)
            result.renamed.append((previous, partner))
    result.new = added
    result.changed_packages = _package_changes(before_packages, after_packages)
    return result


def _order(key: FindingKey) -> tuple[str, str, str]:
    return (key.package_name, key.group_key, key.ecosystem)


def _package_changes(
    before: Iterable[tuple[str, str, str]], after: Iterable[tuple[str, str, str]]
) -> list[PackageChange]:
    old: dict[tuple[str, str], set[str]] = {}
    new: dict[tuple[str, str], set[str]] = {}
    for target, rows in ((old, before), (new, after)):
        for ecosystem, name, version in rows:
            target.setdefault((ecosystem, name), set()).add(version)
    changes = []
    for key in sorted(old.keys() | new.keys()):
        versions_before, versions_after = old.get(key, set()), new.get(key, set())
        if versions_before != versions_after:
            changes.append(
                PackageChange(
                    key[0], key[1], tuple(sorted(versions_before)), tuple(sorted(versions_after))
                )
            )
    return changes
