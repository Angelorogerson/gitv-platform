"""Record OSV answers for the demo lockfiles (public API, no personal data).

Run: uv run python scripts/record_osv.py
Writes tests/fixtures/osv/querybatch_<demo>.json and tests/fixtures/osv/vulns/<id>.json.
"""

import json
from pathlib import Path

import httpx

from gitv.domain.dependencies.models import LockfileKind
from gitv.domain.dependencies.parse import parse_lockfile, unique_components

FIXTURES = Path(__file__).parents[1] / "tests" / "fixtures"
DEMOS = {
    "demo-npm": ("package-lock.json", LockfileKind.PACKAGE_LOCK),
    "demo-python": ("uv.lock", LockfileKind.UV_LOCK),
}


def main() -> None:
    out = FIXTURES / "osv"
    ids: set[str] = set()
    with httpx.Client(base_url="https://api.osv.dev", timeout=30) as client:
        for demo, (filename, kind) in DEMOS.items():
            text = (FIXTURES / "lockfiles" / demo / filename).read_text(encoding="utf-8")
            components = unique_components(parse_lockfile(kind, text, filename).occurrences)
            queries = [
                {"package": {"ecosystem": c.ecosystem.value, "name": c.name}, "version": c.version}
                for c in components
            ]
            response = client.post("/v1/querybatch", json={"queries": queries})
            response.raise_for_status()
            record = {"queries": queries, "response": response.json()}
            (out / f"querybatch_{demo}.json").write_text(json.dumps(record, indent=1) + "\n")
            for result in response.json()["results"]:
                ids.update(v["id"] for v in result.get("vulns", []))
        for osv_id in sorted(ids):
            detail = client.get(f"/v1/vulns/{osv_id}")
            detail.raise_for_status()
            (out / "vulns" / f"{osv_id}.json").write_text(
                json.dumps(detail.json(), indent=1) + "\n"
            )
    print(f"{len(ids)} advisories recorded")


if __name__ == "__main__":
    main()
