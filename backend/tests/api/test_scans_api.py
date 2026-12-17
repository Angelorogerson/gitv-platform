"""AP-4.1/AP-4.2: every stage-A endpoint with success and documented errors."""

import json
from datetime import timedelta

import jsonschema_rs
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from tests.api.conftest import NPM_URL, Api
from tests.conftest import FixedClock

PROBLEM = "application/problem+json"


async def test_post_scan_runs_and_summarizes(api: Api) -> None:
    response = await api.client.post("/api/v1/scans", json={"url": NPM_URL})
    assert response.status_code == 202
    assert response.headers["location"] == f"/api/v1/scans/{response.json()['id']}"
    assert response.json()["status"] == "queued"
    await api.worker.run_once()
    summary = (await api.client.get(f"/api/v1/scans/{response.json()['id']}")).json()
    assert (summary["status"], summary["outcome"]) == ("finished", "completed")
    assert summary["package_count"] == 52
    assert sum(summary["findings_by_priority"].values()) == 20
    assert summary["repository"] == {"owner": "demo", "name": "npm"}


async def test_same_commit_returns_existing_scan(api: Api) -> None:
    first = await api.scan()
    again = await api.client.post("/api/v1/scans", json={"url": NPM_URL})
    assert again.status_code == 200
    assert again.json()["id"] == first["id"]


@pytest.mark.parametrize("url", ["octo/demo", "https://gitlab.com/a/b", "http://github.com/a/b"])
async def test_invalid_url_is_422_problem(api: Api, url: str) -> None:
    response = await api.client.post("/api/v1/scans", json={"url": url})
    assert response.status_code == 422
    assert response.headers["content-type"] == PROBLEM
    body = response.json()
    assert body["code"] == "invalid_repository_url"
    assert url not in response.text


async def test_missing_repository_is_404(api: Api) -> None:
    response = await api.client.post("/api/v1/scans", json={"url": "https://github.com/demo/nope"})
    assert (response.status_code, response.json()["code"]) == (404, "not_found_or_private")


async def test_sixth_scan_in_an_hour_is_429(api: Api, clock: FixedClock) -> None:
    for _ in range(5):
        assert (await api.client.post("/api/v1/scans", json={"url": NPM_URL})).status_code in (
            200,
            202,
        )
    response = await api.client.post("/api/v1/scans", json={"url": NPM_URL})
    assert (response.status_code, response.json()["code"]) == (429, "rate_limit_exceeded")
    assert int(response.headers["retry-after"]) > 0
    clock.current += timedelta(hours=1)
    assert (await api.client.post("/api/v1/scans", json={"url": NPM_URL})).status_code == 200


async def test_queue_full_is_503(api: Api) -> None:
    api_settings = api.client._transport.app.state.container.settings  # type: ignore[attr-defined]
    api_settings.max_queue = 0
    response = await api.client.post("/api/v1/scans", json={"url": NPM_URL})
    assert (response.status_code, response.json()["code"]) == (503, "queue_full")


async def test_unknown_scan_is_404(api: Api) -> None:
    for path in ("", "/findings", "/components", "/report"):
        response = await api.client.get(f"/api/v1/scans/999999{path}")
        assert (response.status_code, response.json()["code"]) == (404, "not_found"), path


async def test_findings_sorted_and_filtered(api: Api) -> None:
    scan = await api.scan()
    base = f"/api/v1/scans/{scan['id']}/findings"
    items = (await api.client.get(base, params={"limit": 100})).json()["items"]
    assert len(items) == 20
    keys = [(i["priority"], -(i["severity"]["score"] or -1), i["package"]["name"]) for i in items]
    assert keys == sorted(keys)  # FR-PR-06
    lodash = next(i for i in items if i["advisory"]["display_id"] == "CVE-2021-23337")
    assert (lodash["priority"], lodash["fixed_version"], lodash["direct"]) == (1, "4.17.21", True)
    assert [r["key"] for r in lodash["reasons"]] == ["severity", "dependency", "scope", "fix"]
    dev = (await api.client.get(base, params={"scope": "dev"})).json()["items"]
    assert {i["package"]["name"] for i in dev} == {"minimist"}
    p1 = (await api.client.get(base, params=[("priority", 1), ("direct", "true")])).json()["items"]
    assert p1 and all(i["priority"] == 1 and i["direct"] for i in p1)
    high = (await api.client.get(base, params={"severity": "high"})).json()["items"]
    assert high and all(i["severity"]["level"] == "high" for i in high)


async def test_findings_pagination_with_cursor(api: Api) -> None:
    scan = await api.scan()
    base = f"/api/v1/scans/{scan['id']}/findings"
    first = (await api.client.get(base, params={"limit": 15})).json()
    second = (
        await api.client.get(base, params={"limit": 15, "cursor": first["next_cursor"]})
    ).json()
    assert len(first["items"]) == 15 and len(second["items"]) == 5
    assert second["next_cursor"] is None
    ids = [i["id"] for i in first["items"] + second["items"]]
    assert len(set(ids)) == 20


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"priority": 5}, {"severity": "x"}, {"cursor": "%%%"}],
)
async def test_findings_bad_parameters_are_422(api: Api, params: dict[str, object]) -> None:
    scan = await api.scan()
    response = await api.client.get(f"/api/v1/scans/{scan['id']}/findings", params=params)
    assert response.status_code == 422
    assert response.json()["code"] in ("validation_error", "invalid_cursor")


async def test_components(api: Api) -> None:
    scan = await api.scan()
    page = (
        await api.client.get(f"/api/v1/scans/{scan['id']}/components", params={"limit": 100})
    ).json()
    assert len(page["items"]) == 52
    qs = next(c for c in page["items"] if c["name"] == "qs")
    assert (qs["path"], qs["direct"], qs["scope"]) == (["express", "qs"], False, "prod")


async def test_report_json_and_markdown(api: Api) -> None:
    scan = await api.scan()
    report = (await api.client.get(f"/api/v1/scans/{scan['id']}/report")).json()
    assert report["repository"] == "demo/npm"
    assert report["package_count"] == 52 and len(report["findings"]) == 20
    markdown = await api.client.get(f"/api/v1/scans/{scan['id']}/report", params={"format": "md"})
    assert markdown.headers["content-type"].startswith("text/markdown")
    assert "| P1 | CVE-2021-23337 | lodash | 4.17.20 |" in markdown.text
    assert report["audit_chain"]["intact"] and report["audit_chain"]["events"] > 0
    assert "Audit trail: hash chain intact" in markdown.text


async def test_fr_ra_06_report_is_byte_stable_and_matches_its_schema(api: Api) -> None:
    scan = await api.scan()
    url = f"/api/v1/scans/{scan['id']}/report"
    first = await api.client.get(url)
    assert first.content == (await api.client.get(url)).content
    assert first.headers["content-type"] == "application/json"
    schema = await api.client.get("/api/v1/schemas/scan-report.json")
    assert schema.headers["content-type"] == "application/schema+json"
    jsonschema_rs.validate(schema.json(), first.json())
    assert first.json()["finished_at"].endswith("Z")
    md = await api.client.get(url, params={"format": "md"})
    assert md.content == (await api.client.get(url, params={"format": "md"})).content


async def test_unknown_schema_is_404(api: Api) -> None:
    assert (await api.client.get("/api/v1/schemas/other.json")).status_code in (404, 422)


async def test_sec_09_report_shows_a_broken_chain(api: Api, engine: AsyncEngine) -> None:
    """Someone with owner rights bypasses the trigger and edits history: the report says so."""
    scan = await api.scan()
    async with engine.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        target = await conn.scalar(text("SELECT max(id) FROM audit_events"))
        await conn.execute(
            text("UPDATE audit_events SET reason = 'edited' WHERE id = :id"), {"id": target}
        )
    report = (await api.client.get(f"/api/v1/scans/{scan['id']}/report")).json()
    assert report["audit_chain"]["intact"] is False
    assert report["audit_chain"]["first_break_id"] == target


async def test_report_of_running_scan_is_409(api: Api) -> None:
    response = await api.client.post("/api/v1/scans", json={"url": NPM_URL})
    report = await api.client.get(f"/api/v1/scans/{response.json()['id']}/report")
    assert (report.status_code, report.json()["code"]) == (409, "scan_not_finished")


async def test_repository_overview_and_404(api: Api) -> None:
    scan = await api.scan()
    overview = (await api.client.get("/api/v1/repositories/demo/npm")).json()
    assert overview["latest_completed_scan_id"] == scan["id"]
    assert sum(overview["open_findings_by_priority"].values()) == 20
    missing = await api.client.get("/api/v1/repositories/demo/unknown")
    assert missing.status_code == 404


async def test_compare_after_update(api: Api, clock: FixedClock) -> None:
    first = await api.scan()
    path = api.folder / "demo" / "npm" / "package-lock.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["packages"]["node_modules/minimist"]["version"] = "1.2.6"
    path.write_text(json.dumps(data), encoding="utf-8")
    clock.current += timedelta(minutes=2)
    second = await api.scan()
    result = await api.client.get(
        "/api/v1/repositories/demo/npm/compare", params={"base": first["id"], "head": second["id"]}
    )
    body = result.json()
    assert [f["package_name"] for f in body["fixed"]] == ["minimist"]
    assert body["changed_packages"] == [
        {
            "ecosystem": "npm",
            "name": "minimist",
            "old_versions": ["1.2.5"],
            "new_versions": ["1.2.6"],
        }
    ]


async def test_compare_errors(api: Api) -> None:
    scan = await api.scan()
    empty = await api.scan("https://github.com/demo/empty")
    params = {"base": scan["id"], "head": 999999}
    assert (
        await api.client.get("/api/v1/repositories/demo/npm/compare", params=params)
    ).status_code == 404
    other = {"base": scan["id"], "head": empty["id"]}
    assert (
        await api.client.get("/api/v1/repositories/demo/npm/compare", params=other)
    ).status_code == 404
    same_repo = {"base": empty["id"], "head": empty["id"]}
    response = await api.client.get("/api/v1/repositories/demo/empty/compare", params=same_repo)
    assert (response.status_code, response.json()["code"]) == (422, "scan_not_comparable")
    missing = await api.client.get("/api/v1/repositories/demo/npm/compare", params={"base": 1})
    assert missing.status_code == 422


async def test_finding_detail(api: Api) -> None:
    scan = await api.scan()
    items = (
        await api.client.get(f"/api/v1/scans/{scan['id']}/findings", params={"limit": 1})
    ).json()["items"]
    detail = (await api.client.get(f"/api/v1/findings/{items[0]['id']}")).json()
    assert detail["priority"] == items[0]["priority"]
    assert detail["due_days"] in (7, 30, 90, None)
    assert detail["links"][0]["url"].startswith("https://osv.dev/vulnerability/")
    assert detail["occurrences"][0]["path"]
    assert detail["history"][0]["type"] == "finding_detected"
    assert (await api.client.get("/api/v1/findings/999999")).status_code == 404


async def test_finding_plan_and_drafts(api: Api) -> None:
    """AP-5.2 and AP-5.3 over the API: every occurrence has a plan, drafts for every finding."""
    scan = await api.scan()
    items = (
        await api.client.get(f"/api/v1/scans/{scan['id']}/findings", params={"limit": 100})
    ).json()["items"]
    measures = set()
    for item in items:
        detail = (await api.client.get(f"/api/v1/findings/{item['id']}")).json()
        plan = detail["occurrences"][0]["plan"]
        measures.add(plan["measure"])
        assert plan["package"] == detail["package_name"]
        display_id = detail["advisory"]["display_id"]
        assert display_id in plan["resolved"] + plan["unresolved"]
        if detail["occurrences"][0]["fixed_version"]:
            assert display_id in plan["resolved"] and plan["candidate"]
        drafts = (await api.client.get(f"/api/v1/findings/{item['id']}/drafts")).json()
        assert display_id in drafts["issue"]["title"]
        assert f"`{display_id}`" in drafts["issue"]["body"]
        assert (drafts["pull_request"] is None) == (plan["candidate"] is None)
    assert "update_direct" in measures and "update_parent" in measures
    assert (await api.client.get("/api/v1/findings/999999/drafts")).status_code == 404


async def test_no_supported_manifests_scan(api: Api) -> None:
    summary = await api.scan("https://github.com/demo/empty")
    assert summary["outcome"] == "no_supported_manifests"
    assert summary["unsupported"] == ["yarn.lock"]


async def test_health_ready_and_openapi(api: Api) -> None:
    assert (await api.client.get("/health")).json()["status"] == "ok"
    assert (await api.client.get("/api/v1/health")).status_code == 200
    assert (await api.client.get("/api/v1/ready")).status_code == 200
    spec = (await api.client.get("/api/v1/openapi.json")).json()
    assert "/api/v1/scans/{scan_id}/findings" in spec["paths"]


async def test_security_headers(api: Api) -> None:
    response = await api.client.get("/api/v1/health")
    headers = response.headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert "'unsafe-inline'" not in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["cache-control"] == "no-store"


async def test_frontend_is_served_with_cache_rules(
    tmp_path_factory: pytest.TempPathFactory, api: Api
) -> None:
    from httpx import ASGITransport, AsyncClient

    from gitv.api.app import create_app
    from gitv.config import Settings

    dist = tmp_path_factory.mktemp("dist")
    (dist / "assets").mkdir()
    (dist / "index.html").write_text("<!doctype html><title>GitV</title>" + " " * 2000)
    (dist / "assets" / "app-abc123.js").write_text("console.log(1)")
    container = api.client._transport.app.state.container  # type: ignore[attr-defined]
    app = create_app(Settings(frontend_dist=str(dist)), container)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as client,
    ):
        page = await client.get("/scans/1", headers={"accept-encoding": "gzip"})
        assert page.status_code == 200 and "GitV" in page.text
        assert page.headers["content-encoding"] == "gzip"
        assert page.headers["cache-control"] == "no-cache"
        asset = await client.get("/assets/app-abc123.js")
        assert "immutable" in asset.headers["cache-control"]
        assert (await client.head("/")).status_code == 200
        api_miss = await client.get("/api/v1/unknown")
        assert api_miss.headers["content-type"] == "application/problem+json"
        assert (await client.get("/../../etc/passwd")).text.startswith("<!doctype html>")
