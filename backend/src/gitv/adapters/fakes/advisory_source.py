"""Advisory source that answers from recorded OSV files (tests/fixtures/osv)."""

import json
from collections.abc import Sequence
from pathlib import Path

from gitv.domain.advisories.models import Advisory, advisory_from_osv
from gitv.domain.dependencies.models import Component
from gitv.ports.advisory_source import AdvisorySourceUnavailableError


class RecordedAdvisorySource:
    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._answers: dict[tuple[str, str, str], list[str]] = {}
        self.unavailable = False
        self.detail_requests: list[str] = []
        for path in sorted(folder.glob("querybatch_*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            for query, result in zip(record["queries"], record["response"]["results"], strict=True):
                key = (query["package"]["ecosystem"], query["package"]["name"], query["version"])
                self._answers[key] = [v["id"] for v in result.get("vulns", [])]

    def add_answer(self, ecosystem: str, name: str, version: str, ids: list[str]) -> None:
        self._answers[(ecosystem, name, version)] = ids

    async def query(self, components: Sequence[Component]) -> dict[str, list[str]]:
        if self.unavailable:
            raise AdvisorySourceUnavailableError("OSV is not reachable")
        return {
            c.purl: list(self._answers.get((c.ecosystem.value, c.name, c.version), []))
            for c in components
            if c.parsable
        }

    async def get_many(self, ids: Sequence[str]) -> dict[str, Advisory]:
        if self.unavailable:
            raise AdvisorySourceUnavailableError("OSV is not reachable")
        result: dict[str, Advisory] = {}
        for osv_id in dict.fromkeys(ids):
            self.detail_requests.append(osv_id)
            path = self._folder / "vulns" / f"{osv_id}.json"
            result[osv_id] = advisory_from_osv(json.loads(path.read_text(encoding="utf-8")))
        return result
