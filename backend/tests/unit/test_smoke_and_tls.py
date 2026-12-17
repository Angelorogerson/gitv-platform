"""Smoke tool (AP-7.4) and TLS rule for the database URL (AP-7.3)."""

import httpx
import pytest
import respx

from gitv.adapters.postgres.db import with_tls
from gitv.tools.smoke import SmokeError, run

BASE = "https://gitv.invalid"
REPO = "https://github.com/demo/npm"
CSP = {"content-security-policy": "default-src 'self'"}
REPORT = {"report": "scan", "repository": "demo/npm", "package_count": 52, "findings": [1, 2]}


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "postgresql://u:p@ep-x.eu-central-1.aws.neon.tech/neondb",
            "postgresql://u:p@ep-x.eu-central-1.aws.neon.tech/neondb?sslmode=require",
        ),
        (
            "postgresql://u:p@ep-x.neon.tech/db?sslmode=require&channel_binding=require",
            "postgresql://u:p@ep-x.neon.tech/db?sslmode=require&channel_binding=require",
        ),
        ("postgresql://u:p@h.example/db?sslmode=verify-full", None),
        ("postgresql://gitv:gitv@localhost:5432/gitv", None),
        ("postgresql://gitv:gitv@db:5432/gitv", None),
    ],
)
def test_ap_7_3_tls_is_required_outside_local_hosts(url: str, expected: str | None) -> None:
    assert with_tls(url) == (expected or url)


@pytest.mark.parametrize("mode", ["disable", "allow", "prefer"])
def test_ap_7_3_weak_sslmode_is_refused(mode: str) -> None:
    with pytest.raises(ValueError, match="TLS"):
        with_tls(f"postgresql://u:p@ep-x.neon.tech/db?sslmode={mode}")


def _mock(router: respx.MockRouter, *, outcome: str = "completed", report: int = 200) -> None:
    router.get("/health").mock(
        side_effect=[httpx.ConnectError("asleep"), httpx.Response(200, json={"status": "ok"})]
    )
    router.get("/api/v1/ready").respond(200, json={"status": "ok"})
    router.post("/api/v1/scans").respond(202, json={"id": 7})
    router.get("/api/v1/scans/7").mock(
        side_effect=[
            httpx.Response(200, json={"status": "running", "outcome": None}),
            httpx.Response(200, json={"status": "finished", "outcome": outcome}),
        ]
    )
    router.get("/api/v1/scans/7/report").respond(report, json=REPORT, headers=CSP)


async def test_smoke_waits_for_cold_start_and_checks_the_report() -> None:
    with respx.mock(base_url=BASE) as router:
        _mock(router)
        async with httpx.AsyncClient(base_url=BASE) as client:
            result = await run(client, [REPO], timeout=10, pause=0)
    assert result.scans == [{"repository": "demo/npm", "scan_id": 7, "packages": 52, "findings": 2}]


@pytest.mark.parametrize(("outcome", "report"), [("rate_limited", 200), ("completed", 404)])
async def test_smoke_fails_on_bad_scan_or_missing_report(outcome: str, report: int) -> None:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        _mock(router, outcome=outcome, report=report)
        async with httpx.AsyncClient(base_url=BASE) as client:
            with pytest.raises(SmokeError):
                await run(client, [REPO], timeout=10, pause=0)


async def test_smoke_fails_when_instance_never_wakes() -> None:
    with respx.mock(base_url=BASE) as router:
        router.get("/health").mock(side_effect=httpx.ConnectError("down"))
        async with httpx.AsyncClient(base_url=BASE) as client:
            with pytest.raises(SmokeError, match="health"):
                await run(client, [REPO], timeout=0, pause=0)
