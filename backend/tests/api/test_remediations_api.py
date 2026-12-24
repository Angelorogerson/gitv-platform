"""Automatic update from start to Fixed through the API (AP-6.5, AP-6.6, 04 Phase 6 Tests).

GitHub is the in-memory ``FakeRemediationHost``; scans run through the real worker and
store. ``on_dispatch`` removes lodash from the folder, so every later scan (of the "branch"
and of the default branch) sees the fixed state.
"""

import json
from datetime import timedelta
from typing import Any

import httpx
import jsonschema_rs

from gitv.domain.remediation.verification import CheckResult
from gitv.ports.remediation_host import WorkflowInputs
from tests.api.conftest import Api
from tests.conftest import FixedClock

PYTHON_URL = "https://github.com/demo/python"


async def _finding(api: Api, package: str, url: str = "https://github.com/demo/npm") -> int:
    scan = await api.scan(url)
    page = (await api.client.get(f"/api/v1/scans/{scan['id']}/findings?limit=100")).json()
    for item in page["items"]:
        if item["package"]["name"] == package:
            finding_id: int = item["id"]
            return finding_id
    raise AssertionError(f"no finding for {package}")


def _remove_lodash(api: Api) -> None:
    lockfile = api.folder / "demo" / "npm" / "package-lock.json"

    def fix(inputs: WorkflowInputs) -> None:
        assert (inputs.package, inputs.directory) == ("lodash", ".")
        data = json.loads(lockfile.read_text())
        data["packages"].pop("node_modules/lodash")
        data["packages"][""].get("dependencies", {}).pop("lodash", None)
        lockfile.write_text(json.dumps(data))

    api.writer.on_dispatch = fix


async def _start(api: Api, finding_id: int, csrf: str, **body: Any) -> httpx.Response:
    return await api.client.post(
        f"/api/v1/findings/{finding_id}/remediations",
        json=body,
        headers={"X-CSRF-Token": csrf},
    )


async def _refresh(api: Api, remediation_id: int, csrf: str, clock: FixedClock) -> dict[str, Any]:
    clock.current += timedelta(seconds=31)
    response = await api.client.post(
        f"/api/v1/remediations/{remediation_id}/refresh", headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()
    return data


async def _state(api: Api, finding_id: int) -> dict[str, Any]:
    data: dict[str, Any] = (await api.client.get(f"/api/v1/findings/{finding_id}")).json()
    return data


async def test_full_cycle_from_plan_to_fixed(api: Api, clock: FixedClock) -> None:
    finding_id = await _finding(api, "lodash")
    _remove_lodash(api)
    csrf = await api.sign_in()

    started = await _start(api, finding_id, csrf)
    assert started.status_code == 201, started.text
    remediation = started.json()
    assert remediation["step"] == "dispatched"
    assert remediation["branch"].startswith(f"gitv/fix-{finding_id}-")
    assert (remediation["installed_version"], remediation["target_version"]) == (
        "4.17.20",
        "4.18.0",
    )
    (_, base, inputs) = api.writer.dispatched[0]
    assert (base, inputs.ecosystem, inputs.version) == ("main", "npm", "4.18.0")
    assert (await _state(api, finding_id))["state"] == "remediation_planned"

    first = await _refresh(api, remediation["id"], csrf, clock)
    assert first["step"] == "pull_request_open"
    assert first["validation"] == "passed"
    assert first["pr_number"] == 101
    assert first["branch_scan_id"] is not None
    assert (await _state(api, finding_id))["state"] == "validation_running"
    title, body = api.writer.texts[101]
    assert "lodash" in title and "CVE" in body

    await api.worker.run_once()  # scan of the pull request commit
    on_branch = await _refresh(api, remediation["id"], csrf, clock)
    assert on_branch["step"] == "verified_on_branch"
    assert (await _state(api, finding_id))["state"] == "validation_running"

    unchanged = await _refresh(api, remediation["id"], csrf, clock)
    assert unchanged["step"] == "verified_on_branch"  # FR-CV-05: not Fixed before the merge

    api.writer.merge(101)
    merged = await _refresh(api, remediation["id"], csrf, clock)
    assert merged["step"] == "merged"
    await api.worker.run_once()  # scan of the default branch after the merge
    fixed = await _refresh(api, remediation["id"], csrf, clock)
    assert fixed["step"] == "fixed"
    assert fixed["finished_at"] is not None

    detail = await _state(api, finding_id)
    assert detail["state"] == "fixed"
    changes = [h for h in detail["history"] if h["type"] == "state_changed"]
    assert [h["refs"]["event"] for h in changes] == [
        "plan",
        "link_pull_request",
        "checks_started",
        "verified",
    ]
    assert len(changes[-1]["refs"]["evidence"]) == 3
    steps = [h["new_value"] for h in detail["history"] if h["type"] == "remediation_step"]
    assert steps == [
        "branch_pushed",
        "pull_request_open",
        "verified_on_branch",
        "merged",
        "fixed",
    ]

    compare = await api.client.get(
        "/api/v1/repositories/demo/npm/compare",
        params={"base": fixed["before_scan_id"], "head": fixed["after_scan_id"]},
    )
    result = compare.json()  # FR-CV-06
    assert "lodash" in {f["package_name"] for f in result["fixed"]}
    assert "lodash" not in {f["package_name"] for f in result["unchanged"] + result["new"]}

    latest = (await api.client.get(f"/api/v1/findings/{finding_id}/remediation")).json()
    assert latest["id"] == remediation["id"]
    # FR-RA-05, FR-RA-06: remediation report, schema-valid and byte-stable
    url = f"/api/v1/remediations/{remediation['id']}/report"
    first_bytes = (await api.client.get(url)).content
    assert first_bytes == (await api.client.get(url)).content
    report = json.loads(first_bytes)
    schema = (await api.client.get("/api/v1/schemas/remediation-report.json")).json()
    jsonschema_rs.validate(schema, report)
    assert report["result"]["step"] == "fixed" and report["finding"]["state"] == "fixed"
    assert report["pull_request"]["number"] == 101 and report["validation"] == "passed"
    assert report["before_after"]["compare"].startswith("/repositories/demo/npm?base=")
    assert report["audit_chain"]["intact"]
    markdown = (await api.client.get(url, params={"format": "md"})).text
    assert "- Result: fixed" in markdown and "| test | completed | success |" in markdown


async def test_fr_cv_04_failing_check_goes_back_to_planned(api: Api, clock: FixedClock) -> None:
    finding_id = await _finding(api, "lodash")
    api.writer.checks = (
        CheckResult("lint", "completed", "success", "https://github.invalid/checks/1"),
        CheckResult("unit", "completed", "failure", "https://github.invalid/checks/2"),
    )
    csrf = await api.sign_in()
    remediation = (await _start(api, finding_id, csrf)).json()
    result = await _refresh(api, remediation["id"], csrf, clock)
    assert result["step"] == "failed"
    assert result["validation"] == "failed"
    assert result["failure"] == {
        "code": "checks_failed",
        "detail": "Checks failed: unit",
        "url": "https://github.invalid/checks/2",
    }
    detail = await _state(api, finding_id)
    assert detail["state"] == "remediation_planned"
    last = detail["history"][-2]  # the step change of the remediation follows
    assert last["refs"]["event"] == "validation_failed"
    assert last["refs"]["failed_checks"] == ["unit"]

    again = await _start(api, finding_id, csrf)  # a new attempt is possible
    assert again.status_code == 201


async def test_fr_cv_03_no_checks_after_ten_minutes(api: Api, clock: FixedClock) -> None:
    finding_id = await _finding(api, "lodash")
    api.writer.checks = ()
    csrf = await api.sign_in()
    remediation = (await _start(api, finding_id, csrf)).json()
    waiting = await _refresh(api, remediation["id"], csrf, clock)
    assert (waiting["step"], waiting["validation"]) == ("pull_request_open", "pending")
    assert (await _state(api, finding_id))["state"] == "change_proposed"
    clock.current += timedelta(minutes=10)
    result = await _refresh(api, remediation["id"], csrf, clock)
    assert (result["step"], result["failure"]["code"]) == ("failed", "no_checks")
    assert (await _state(api, finding_id))["state"] == "remediation_planned"


async def test_closed_pull_request_goes_back_to_planned(api: Api, clock: FixedClock) -> None:
    finding_id = await _finding(api, "lodash")
    api.writer.checks = ()
    csrf = await api.sign_in()
    remediation = (await _start(api, finding_id, csrf)).json()
    await _refresh(api, remediation["id"], csrf, clock)
    api.writer.close(101)
    result = await _refresh(api, remediation["id"], csrf, clock)
    assert result["step"] == "closed"
    assert (await _state(api, finding_id))["state"] == "remediation_planned"


async def test_op_22_closed_pull_request_during_validation_goes_back_to_planned(
    api: Api, clock: FixedClock
) -> None:
    """OP-22 (B-19): Validation Running -> Remediation Planned when the PR is closed unmerged."""
    finding_id = await _finding(api, "lodash")
    api.writer.checks = (CheckResult("unit", "in_progress", None, "https://github.invalid/c/1"),)
    csrf = await api.sign_in()
    remediation = (await _start(api, finding_id, csrf)).json()
    await _refresh(api, remediation["id"], csrf, clock)
    assert (await _state(api, finding_id))["state"] == "validation_running"
    api.writer.close(101)
    result = await _refresh(api, remediation["id"], csrf, clock)
    assert result["step"] == "closed"
    detail = await _state(api, finding_id)
    assert detail["state"] == "remediation_planned"
    changes = [h for h in detail["history"] if h["type"] == "state_changed"]
    assert changes[-1]["refs"]["event"] == "pull_request_closed"
    again = await _start(api, finding_id, csrf)  # no dead end: a new attempt is possible
    assert again.status_code == 201


async def test_op_22_finding_still_on_branch_goes_back_to_planned(
    api: Api, clock: FixedClock
) -> None:
    """OP-22: green checks, but the scan of the PR commit still contains the finding."""
    finding_id = await _finding(api, "lodash")  # no on_dispatch: the update changes nothing
    csrf = await api.sign_in()
    remediation = (await _start(api, finding_id, csrf)).json()
    await _refresh(api, remediation["id"], csrf, clock)
    await api.worker.run_once()  # scan of the pull request commit
    result = await _refresh(api, remediation["id"], csrf, clock)
    assert (result["step"], result["failure"]["code"]) == ("failed", "not_resolved_on_branch")
    detail = await _state(api, finding_id)
    assert detail["state"] == "remediation_planned"
    last = [h for h in detail["history"] if h["type"] == "state_changed"][-1]
    assert (last["refs"]["event"], last["refs"]["failure"]) == ("validation_failed", "not_resolved")
    assert (await _start(api, finding_id, csrf)).status_code == 201


async def test_op_22_finding_still_on_default_branch_goes_back_to_planned(
    api: Api, clock: FixedClock
) -> None:
    """OP-22: branch clean and merged, but the default branch still contains the finding."""
    finding_id = await _finding(api, "lodash")
    lockfile = api.folder / "demo" / "npm" / "package-lock.json"
    original = lockfile.read_text()
    _remove_lodash(api)
    csrf = await api.sign_in()
    remediation = (await _start(api, finding_id, csrf)).json()
    await _refresh(api, remediation["id"], csrf, clock)
    await api.worker.run_once()  # scan of the pull request commit, without lodash
    on_branch = await _refresh(api, remediation["id"], csrf, clock)
    assert on_branch["step"] == "verified_on_branch"
    lockfile.write_text(original)  # someone brings lodash back on the default branch
    api.writer.merge(101)
    await _refresh(api, remediation["id"], csrf, clock)
    await api.worker.run_once()  # scan of the default branch after the merge
    result = await _refresh(api, remediation["id"], csrf, clock)
    assert (result["step"], result["failure"]["code"]) == ("failed", "not_resolved_on_default")
    detail = await _state(api, finding_id)
    assert detail["state"] == "remediation_planned"
    last = [h for h in detail["history"] if h["type"] == "state_changed"][-1]
    assert (last["refs"]["event"], last["refs"]["failure"]) == ("validation_failed", "not_resolved")


async def test_failed_workflow_run_is_reported_with_link(api: Api, clock: FixedClock) -> None:
    finding_id = await _finding(api, "lodash")
    api.writer.run_conclusion = "failure"
    csrf = await api.sign_in()
    remediation = (await _start(api, finding_id, csrf)).json()
    result = await _refresh(api, remediation["id"], csrf, clock)
    assert result["failure"] == {
        "code": "workflow_failed",
        "detail": "The update workflow ended with failure",
        "url": "https://github.invalid/runs/1",
    }


async def test_run_still_in_progress_keeps_waiting(api: Api, clock: FixedClock) -> None:
    finding_id = await _finding(api, "lodash")
    api.writer.run_conclusion = None
    csrf = await api.sign_in()
    remediation = (await _start(api, finding_id, csrf)).json()
    result = await _refresh(api, remediation["id"], csrf, clock)
    assert (result["step"], result["workflow_run_url"]) == (
        "dispatched",
        "https://github.invalid/runs/1",
    )


async def test_fr_cv_02_refresh_at_most_every_30_seconds(api: Api, clock: FixedClock) -> None:
    finding_id = await _finding(api, "lodash")
    api.writer.run_conclusion = None
    csrf = await api.sign_in()
    remediation = (await _start(api, finding_id, csrf)).json()
    await _refresh(api, remediation["id"], csrf, clock)
    clock.current += timedelta(seconds=10)
    again = await api.client.post(
        f"/api/v1/remediations/{remediation['id']}/refresh", headers={"X-CSRF-Token": csrf}
    )
    assert again.status_code == 429
    assert again.json()["code"] == "refresh_too_soon"
    assert again.headers["Retry-After"] == "30"


async def test_fr_rw_07_major_update_needs_confirmation(api: Api) -> None:
    finding_id = await _finding(api, "black", PYTHON_URL)
    csrf = await api.sign_in()
    refused = await _start(api, finding_id, csrf)
    assert refused.status_code == 422
    assert refused.json()["code"] == "major_update_needs_confirmation"
    assert api.writer.dispatched == []
    confirmed = await _start(api, finding_id, csrf, confirm_major=True)
    assert confirmed.status_code == 201
    assert confirmed.json()["major_update"] is True
    assert api.writer.dispatched[0][2].ecosystem == "PyPI"


async def test_fr_rw_07_only_direct_updates(api: Api) -> None:
    finding_id = await _finding(api, "qs")
    csrf = await api.sign_in()
    response = await _start(api, finding_id, csrf)
    assert response.status_code == 422
    assert response.json()["code"] == "measure_not_automatic"


async def test_fr_rw_07_foreign_repository_cannot_be_changed(api: Api) -> None:
    (api.folder / "other" / "npm").mkdir(parents=True)
    (api.folder / "demo" / "npm" / "package-lock.json").replace(
        api.folder / "other" / "npm" / "package-lock.json"
    )
    finding_id = await _finding(api, "lodash", "https://github.com/other/npm")
    csrf = await api.sign_in()
    response = await _start(api, finding_id, csrf)
    assert response.status_code == 403
    assert response.json()["code"] == "installation_required"
    assert api.writer.dispatched == []


async def test_second_start_while_one_runs_is_409(api: Api) -> None:
    finding_id = await _finding(api, "lodash")
    csrf = await api.sign_in()
    assert (await _start(api, finding_id, csrf)).status_code == 201
    second = await _start(api, finding_id, csrf)
    assert second.status_code == 409
    assert second.json()["code"] == "remediation_active"


async def test_missing_workflow_is_409_and_nothing_is_stored(api: Api) -> None:
    finding_id = await _finding(api, "lodash")
    api.writer.workflow_present = False
    csrf = await api.sign_in()
    response = await _start(api, finding_id, csrf)
    assert response.status_code == 409
    assert response.json()["code"] == "workflow_missing"
    latest = await api.client.get(f"/api/v1/findings/{finding_id}/remediation")
    assert latest.json() is None


async def test_accepted_risk_cannot_be_remediated(api: Api, clock: FixedClock) -> None:
    finding_id = await _finding(api, "lodash")
    csrf = await api.sign_in()
    expires = (clock.current + timedelta(days=30)).date().isoformat()
    await api.client.post(
        f"/api/v1/findings/{finding_id}/transitions",
        json={"target": "accepted_risk", "reason": "Not reachable", "expires_on": expires},
        headers={"X-CSRF-Token": csrf},
    )
    response = await _start(api, finding_id, csrf)
    assert response.status_code == 409
    assert response.json()["code"] == "invalid_transition"


async def test_start_needs_session_and_csrf(api: Api) -> None:
    finding_id = await _finding(api, "lodash")
    anonymous = await api.client.post(f"/api/v1/findings/{finding_id}/remediations", json={})
    assert anonymous.status_code == 401
    await api.sign_in()
    no_csrf = await api.client.post(f"/api/v1/findings/{finding_id}/remediations", json={})
    assert no_csrf.status_code == 403


async def test_remediation_report_of_unknown_attempt_is_404(api: Api) -> None:
    response = await api.client.get("/api/v1/remediations/999/report")
    assert response.status_code == 404
