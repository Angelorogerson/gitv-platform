"""Compare GitV with OSV-Scanner and measure scan time (AP-3.5, Z1, OP-11).

Usage:
  uv run python scripts/compare_osv_scanner.py --folder ../../gitv-demo-npm \
      --folder ../../gitv-demo-python
  uv run python scripts/compare_osv_scanner.py --url https://github.com/facebook/create-react-app

A folder is also scanned with OSV-Scanner (Docker image), a URL is only timed.
The GitV time covers reading files, parsing, the OSV queries and all details,
without the database (stored in a second step in production).
"""

import argparse
import asyncio
import json
import shutil
import subprocess
import time
from pathlib import Path

from gitv.adapters.fakes.repository_host import FolderRepositoryHost
from gitv.adapters.github.client import GitHubRepositoryHost
from gitv.adapters.osv.client import OsvAdvisorySource
from gitv.domain.dependencies.parse import unique_components
from gitv.domain.findings.detect import detect_findings
from gitv.domain.repository.ref import RepoRef, parse_repo_url
from gitv.services.collect import CollectedDependencies, collect_dependencies

SCANNER = "ghcr.io/google/osv-scanner:latest"


async def gitv_scan(collect: CollectedDependencies) -> tuple[set[str], int]:
    components = unique_components(collect.occurrences)
    async with OsvAdvisorySource.create_client() as client:
        osv = OsvAdvisorySource(client)
        ids = await osv.query(components)
        details = await osv.get_many([i for found in ids.values() for i in found])
    findings = detect_findings(collect.occurrences, ids, details)
    return {i for found in ids.values() for i in found}, len(findings)


def scanner_ids(folder: Path) -> set[str]:
    docker = shutil.which("docker")
    if docker is None:
        raise SystemExit("docker is required for OSV-Scanner")
    command = [docker, "run", "--rm", "-v", f"{folder}:/src:ro", SCANNER]
    command += ["scan", "source", "--format", "json", "/src"]
    out = subprocess.run(command, capture_output=True, text=True, check=False).stdout  # noqa: S603
    data = json.loads(out)
    return {v["id"] for r in data["results"] for p in r["packages"] for v in p["vulnerabilities"]}


async def measure(target: str, is_folder: bool) -> str:
    start = time.perf_counter()
    if is_folder:
        folder = Path(target).resolve()
        host = FolderRepositoryHost(folder.parent.parent)
        collected = await collect_dependencies(host, RepoRef(folder.parent.name, folder.name))
    else:
        async with GitHubRepositoryHost.create_client() as client:
            collected = await collect_dependencies(
                GitHubRepositoryHost(client), parse_repo_url(target)
            )
    ids, _findings = await gitv_scan(collected)
    seconds = time.perf_counter() - start
    packages = len(unique_components(collected.occurrences))
    name = collected.repository.ref.full_name
    if not is_folder:
        return f"| {name} | {packages} | - | {len(ids)} | - | - | {seconds:.1f} s |"
    expected = scanner_ids(Path(target).resolve())
    return (
        f"| {name} | {packages} | {len(expected)} | {len(ids)} | "
        f"{len(ids - expected)} | {len(expected - ids)} | {seconds:.1f} s |"
    )


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", action="append", default=[])
    parser.add_argument("--url", action="append", default=[])
    args = parser.parse_args()
    print("| Repository | Pakete | OSV-Scanner | GitV | Nur GitV | Nur OSV-Scanner | Dauer GitV |")
    print("|---|---|---|---|---|---|---|")
    for folder in args.folder:
        print(await measure(folder, True))
    for url in args.url:
        print(await measure(url, False))


if __name__ == "__main__":
    asyncio.run(main())
