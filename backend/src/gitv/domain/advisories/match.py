"""Advisory groups and corrected version for one component."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from gitv.domain.advisories.fixed import fixed_version
from gitv.domain.advisories.group import AdvisoryGroup, group_advisories
from gitv.domain.advisories.models import Advisory
from gitv.domain.dependencies.models import Component


@dataclass(frozen=True, slots=True)
class ComponentFinding:
    component: Component
    group: AdvisoryGroup
    fixed_version: str | None

    @property
    def fix_available(self) -> bool:
        return self.fixed_version is not None


def match_component(
    component: Component, ids: Sequence[str], advisories: Mapping[str, Advisory]
) -> list[ComponentFinding]:
    groups = group_advisories(advisories[i] for i in ids if i in advisories)
    return [
        ComponentFinding(
            component=component,
            group=group,
            fixed_version=fixed_version(
                group.advisories, component.ecosystem, component.name, component.version
            ),
        )
        for group in groups
    ]
