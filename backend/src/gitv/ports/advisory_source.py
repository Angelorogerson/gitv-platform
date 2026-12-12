"""Port to the advisory source (AP-2.2). Only OSV is implemented (ADR-0005)."""

from collections.abc import Sequence
from typing import Protocol

from gitv.domain.advisories.models import Advisory
from gitv.domain.dependencies.models import Component
from gitv.domain.errors import GitvError


class AdvisorySourceUnavailableError(GitvError):
    """The source did not answer; a scan must never store "no findings" then (FR-VI-07)."""

    code = "advisory_source_unavailable"


class AdvisorySource(Protocol):
    async def query(self, components: Sequence[Component]) -> dict[str, list[str]]:
        """Advisory ids per purl; only components with a parsable version are asked."""
        ...

    async def get_many(self, ids: Sequence[str]) -> dict[str, Advisory]: ...
