"""Smoke test and seed of a running instance (AP-7.3, AP-7.4).

    python -m gitv.tools.smoke https://gitv-platform.onrender.com
    python -m gitv.tools.smoke http://127.0.0.1:8000 --repo https://github.com/demo/npm

1. Waits for ``/health`` (the free host sleeps; the first call may take a minute).
2. ``/api/v1/ready`` must answer 200 (database reachable).
3. Scans every demo repository and waits until the scan is finished.
4. Fetches the JSON report and checks kind, package count and the security headers.

Running it again is harmless: a scan of an unchanged commit is reused, so the same run also
seeds the demo data for the start page (OP-21). Exit code 0 means every check passed.
"""

import argparse
import asyncio
import json
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass, field

import httpx

DEMO_REPOS = (
    "https://github.com/Angelorogerson/gitv-demo-npm",
    "https://github.com/Angelorogerson/gitv-demo-python",
)


class SmokeError(Exception):
    """A check failed; the message says which one."""


@dataclass
class SmokeResult:
    scans: list[dict[str, object]] = field(default_factory=list)
    seconds: float = 0.0


async def _wait_until_up(client: httpx.AsyncClient, deadline: float, pause: float) -> None:
    while True:
        try:
            if (await client.get("/health")).status_code == 200:
                return
        except httpx.TransportError:
            pass
        if time.monotonic() > deadline:
            raise SmokeError("instance did not answer /health in time")
        await asyncio.sleep(pause)


async def run(
    client: httpx.AsyncClient,
    repos: Sequence[str] = DEMO_REPOS,
    timeout: float = 240.0,
    pause: float = 2.0,
) -> SmokeResult:
    start = time.monotonic()
    deadline = start + timeout
    await _wait_until_up(client, deadline, pause)
    ready = await client.get("/api/v1/ready")
    if ready.status_code != 200:
        raise SmokeError(f"/api/v1/ready answered {ready.status_code}")
    result = SmokeResult()
    for url in repos:
        created = await client.post("/api/v1/scans", json={"url": url})
        if created.status_code not in (200, 202):
            raise SmokeError(f"scan of {url} answered {created.status_code}: {created.text[:200]}")
        scan_id = created.json()["id"]
        while True:
            scan = (await client.get(f"/api/v1/scans/{scan_id}")).json()
            if scan["status"] == "finished":
                break
            if time.monotonic() > deadline:
                raise SmokeError(f"scan {scan_id} of {url} did not finish in time")
            await asyncio.sleep(pause)
        if scan["outcome"] != "completed":
            raise SmokeError(f"scan {scan_id} of {url} ended with {scan['outcome']}")
        report = await client.get(f"/api/v1/scans/{scan_id}/report")
        if report.status_code != 200 or report.json().get("report") != "scan":
            raise SmokeError(f"report of scan {scan_id} is not available")
        if "content-security-policy" not in report.headers:
            raise SmokeError("security headers are missing")
        body = report.json()
        if body["package_count"] <= 0:
            raise SmokeError(f"report of scan {scan_id} lists no packages")
        result.scans.append(
            {
                "repository": body["repository"],
                "scan_id": scan_id,
                "packages": body["package_count"],
                "findings": len(body["findings"]),
            }
        )
    result.seconds = round(time.monotonic() - start, 1)
    return result


async def _main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke test and seed of a GitV instance")
    parser.add_argument("base_url")
    parser.add_argument("--repo", action="append", help="repository URL (default: demo repos)")
    parser.add_argument("--timeout", type=float, default=240.0)
    args = parser.parse_args(argv)
    async with httpx.AsyncClient(base_url=args.base_url, timeout=30.0) as client:
        try:
            result = await run(client, args.repo or DEMO_REPOS, args.timeout)
        except SmokeError as exc:
            print(f"smoke test failed: {exc}", file=sys.stderr)
            return 1
    print(json.dumps({"ok": True, "seconds": result.seconds, "scans": result.scans}, indent=2))
    return 0


def main() -> None:
    sys.exit(asyncio.run(_main()))


if __name__ == "__main__":
    main()
