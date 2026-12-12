"""Phase-2 gate: GitV finds the same advisory ids as OSV-Scanner (docs/baseline)."""

import json
from pathlib import Path

import pytest

from gitv.adapters.fakes.advisory_source import RecordedAdvisorySource
from gitv.domain.advisories.match import match_component
from gitv.domain.dependencies.models import LockfileKind
from gitv.domain.dependencies.parse import parse_lockfile, unique_components

FIXTURES = Path(__file__).parents[1] / "fixtures"
BASELINE = Path(__file__).parents[3] / "docs" / "baseline"
DEMOS = [
    ("demo-npm", "package-lock.json", LockfileKind.PACKAGE_LOCK, 21),
    ("demo-python", "uv.lock", LockfileKind.UV_LOCK, 33),
]


@pytest.mark.parametrize(("demo", "filename", "kind", "count"), DEMOS)
async def test_same_ids_as_osv_scanner(
    demo: str, filename: str, kind: LockfileKind, count: int
) -> None:
    text = (FIXTURES / "lockfiles" / demo / filename).read_text(encoding="utf-8")
    components = unique_components(parse_lockfile(kind, text, filename).occurrences)
    source = RecordedAdvisorySource(FIXTURES / "osv")
    ids = await source.query(components)
    details = await source.get_many([i for found in ids.values() for i in found])
    findings = [f for c in components for f in match_component(c, ids[c.purl], details)]
    gitv_ids = {a.id for f in findings for a in f.group.advisories}

    scanner = json.loads((BASELINE / f"osv-scanner_gitv-{demo}_2026-12-12.json").read_text())
    scanner_ids = {
        v["id"] for r in scanner["results"] for p in r["packages"] for v in p["vulnerabilities"]
    }
    assert gitv_ids == scanner_ids
    assert len(gitv_ids) == count
    assert all(f.group.severity.level.value != "unknown" or f.group.ids for f in findings)
