"""Peak memory of the app container while it scans a large lockfile (AP-7.2, 04 Phase 7 Tor).

Starts PostgreSQL and the GitV image in a private Docker network, serves the lockfile through
the folder fake (so no GitHub quota is used), asks OSV for real, samples ``docker stats``
every half second and prints the peak. Goal: below 400 MB (Render Free has 512 MB).

    uv run python scripts/measure_memory.py --image gitv:local
    uv run python scripts/measure_memory.py --lockfile path/to/package-lock.json

Uses only the standard library and the ``docker`` command. Everything it starts is removed.
"""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LOCKFILE = (
    ROOT / "tests" / "fixtures" / "lockfiles" / "real" / "typescript_package-lock.json"
)
LIMIT_MB = 400
_UNITS = {
    "b": 1 / 2**20,
    "kib": 1 / 1024,
    "mib": 1,
    "gib": 1024,
    "kb": 1 / 1000,
    "mb": 1,
    "gb": 1000,
}


def _docker(*args: str, check: bool = True) -> str:
    result = subprocess.run(  # noqa: S603
        ["docker", *args],  # noqa: S607 - the docker CLI on PATH
        capture_output=True,
        text=True,
        check=check,
    )
    return result.stdout.strip()


def _mib(usage: str) -> float:
    """'123.4MiB / 7.6GiB' -> 123.4"""
    match = re.match(r"\s*([\d.]+)\s*([A-Za-z]+)", usage)
    if not match:
        return 0.0
    return float(match.group(1)) * _UNITS.get(match.group(2).lower(), 1)


def _get(url: str) -> dict[str, object]:
    with urllib.request.urlopen(url, timeout=5) as response:  # noqa: S310 - local address
        data: dict[str, object] = json.loads(response.read())
        return data


def _post(url: str, body: dict[str, str]) -> dict[str, object]:
    request = urllib.request.Request(  # noqa: S310 - local address
        url, json.dumps(body).encode(), {"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
        data: dict[str, object] = json.loads(response.read())
        return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--image", default="gitv:local")
    parser.add_argument("--lockfile", type=Path, default=DEFAULT_LOCKFILE)
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()

    tag = uuid.uuid4().hex[:8]
    network, db, app = f"gitv-mem-{tag}", f"gitv-mem-db-{tag}", f"gitv-mem-app-{tag}"
    repos = Path(tempfile.mkdtemp(prefix="gitv-mem-"))
    target = repos / "measure" / "big"
    target.mkdir(parents=True)
    shutil.copy(args.lockfile, target / args.lockfile.name.split("_")[-1])
    base = f"http://127.0.0.1:{args.port}"
    peak, samples = 0.0, 0
    try:
        _docker("network", "create", network)
        _docker(
            "run", "-d", "--name", db, "--network", network, "--network-alias", "db",
            "-e", "POSTGRES_PASSWORD=measure", "-e", "POSTGRES_DB=gitv", "postgres:17",
        )  # fmt: skip
        time.sleep(4)
        _docker(
            "run", "-d", "--name", app, "--network", network, "-p", f"127.0.0.1:{args.port}:8000",
            "-v", f"{repos}:/repos:ro",
            "-e", "GITV_ENVIRONMENT=development", "-e", "GITV_FAKE_REPOS_DIR=/repos",
            # Host "db" counts as local, so the TLS rule (AP-7.3) allows plain text in this network.
            "-e", "GITV_DATABASE_URL=postgresql+psycopg://postgres:measure@db:5432/gitv",
            args.image,
        )  # fmt: skip
        deadline = time.monotonic() + 90
        while True:
            try:
                _get(f"{base}/api/v1/ready")
                break
            except OSError:
                if time.monotonic() > deadline:
                    logs = subprocess.run(  # noqa: S603
                        ["docker", "logs", "--tail", "40", app],  # noqa: S607
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    raise SystemExit("app not ready:\n" + logs.stdout + logs.stderr) from None
                time.sleep(1)
        idle = _mib(_docker("stats", "--no-stream", "--format", "{{.MemUsage}}", app))
        scan = _post(f"{base}/api/v1/scans", {"url": "https://github.com/measure/big"})
        start = time.monotonic()
        while True:
            peak = max(
                peak, _mib(_docker("stats", "--no-stream", "--format", "{{.MemUsage}}", app))
            )
            samples += 1
            state = _get(f"{base}/api/v1/scans/{scan['id']}")
            if state["status"] == "finished" or time.monotonic() - start > args.timeout:
                break
            time.sleep(0.5)
        seconds = time.monotonic() - start
        print(
            json.dumps(
                {
                    "image": args.image,
                    "lockfile": args.lockfile.name,
                    "packages": state.get("package_count"),
                    "outcome": state.get("outcome"),
                    "idle_mib": round(idle, 1),
                    "peak_mib": round(peak, 1),
                    "samples": samples,
                    "seconds": round(seconds, 1),
                    "below_limit": peak < LIMIT_MB,
                },
                indent=2,
            )
        )
    finally:
        _docker("rm", "-f", app, db, check=False)
        _docker("network", "rm", network, check=False)
        shutil.rmtree(repos, ignore_errors=True)


if __name__ == "__main__":
    main()
