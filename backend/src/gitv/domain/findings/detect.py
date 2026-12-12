"""Build findings of one scan from occurrences and advisories (FR-VI-08, FR-PR)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from gitv.domain.advisories.match import match_component
from gitv.domain.advisories.models import Advisory
from gitv.domain.advisories.severity import Severity
from gitv.domain.dependencies.models import Occurrence
from gitv.domain.dependencies.parse import unique_components
from gitv.domain.priority.rules import Priority, prioritize


@dataclass(frozen=True, slots=True)
class FindingKey:
    """Identity without version (FR-VI-08); the repository is implied by the scan."""

    ecosystem: str
    package_name: str
    group_key: str


@dataclass(frozen=True, slots=True)
class DetectedOccurrence:
    occurrence: Occurrence
    fixed_version: str | None
    priority: Priority


@dataclass(slots=True)
class DetectedFinding:
    key: FindingKey
    ids: tuple[str, ...]
    summary: str
    severity: Severity
    occurrences: list[DetectedOccurrence] = field(default_factory=list)

    @property
    def priority(self) -> int:
        """The most urgent occurrence decides."""
        return min(o.priority.value for o in self.occurrences)


def detect_findings(
    occurrences: Sequence[Occurrence],
    ids_by_purl: Mapping[str, Sequence[str]],
    advisories: Mapping[str, Advisory],
) -> list[DetectedFinding]:
    by_purl: dict[str, list[Occurrence]] = {}
    for occurrence in occurrences:
        by_purl.setdefault(occurrence.component.purl, []).append(occurrence)
    findings: dict[FindingKey, DetectedFinding] = {}
    for component in unique_components(occurrences):
        for match in match_component(component, ids_by_purl.get(component.purl, []), advisories):
            key = FindingKey(component.ecosystem.value, component.name, match.group.display_id)
            finding = findings.get(key)
            if finding is None:
                summary = next((a.summary for a in match.group.advisories if a.summary), "")
                finding = DetectedFinding(key, match.group.ids, summary, match.group.severity)
                findings[key] = finding
            for occurrence in by_purl[component.purl]:
                finding.occurrences.append(
                    DetectedOccurrence(
                        occurrence=occurrence,
                        fixed_version=match.fixed_version,
                        priority=prioritize(
                            match.group.severity,
                            occurrence.direct,
                            occurrence.scope,
                            match.fixed_version,
                        ),
                    )
                )
    return list(findings.values())
