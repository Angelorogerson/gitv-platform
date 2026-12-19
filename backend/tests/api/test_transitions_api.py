"""State changes through the API (AP-5.6, US-07, US-08, 04 Phase 5 Tor)."""

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.postgres.tables import audit_events, risk_decisions
from tests.api.conftest import Api

PYTHON_URL = "https://github.com/demo/python"


async def _post(api: Api, finding_id: int, csrf: str, **body: object):  # type: ignore[no-untyped-def]
    return await api.client.post(
        f"/api/v1/findings/{finding_id}/transitions", json=body, headers={"X-CSRF-Token": csrf}
    )


async def _state_events(engine: AsyncEngine, finding_id: int) -> int:
    async with engine.connect() as conn:
        return int(
            await conn.scalar(
                select(func.count()).where(
                    audit_events.c.finding_id == finding_id,
                    audit_events.c.type == "state_changed",
                )
            )
        )


async def test_detail_lists_allowed_targets_from_the_api(api: Api) -> None:
    finding_id = await api.first_finding_id()
    detail = (await api.client.get(f"/api/v1/findings/{finding_id}")).json()
    assert detail["state"] == "open"
    assert detail["allowed_targets"] == [
        "triaged",
        "remediation_planned",
        "accepted_risk",
        "false_positive",
    ]


async def test_ak_07_2_and_07_7_triage_writes_exactly_one_audit_event(
    api: Api, engine: AsyncEngine
) -> None:
    finding_id = await api.first_finding_id()
    csrf = await api.sign_in()
    response = await _post(api, finding_id, csrf, target="triaged")
    assert response.status_code == 200, response.text
    assert response.json() == {
        "state": "triaged",
        "allowed_targets": ["remediation_planned", "accepted_risk", "false_positive"],
    }
    assert await _state_events(engine, finding_id) == 1
    history = (await api.client.get(f"/api/v1/findings/{finding_id}")).json()["history"]
    change = history[-1]
    assert (change["actor"], change["old_value"], change["new_value"]) == (
        "user:alice",
        "open",
        "triaged",
    )


async def test_ak_07_2_not_listed_transition_is_409(api: Api, engine: AsyncEngine) -> None:
    finding_id = await api.first_finding_id()
    csrf = await api.sign_in()
    response = await _post(api, finding_id, csrf, target="change_proposed", pull_request=7)
    assert response.status_code == 409
    assert response.json()["code"] == "invalid_transition"
    for target in ("fixed", "validation_running", "open"):
        response = await _post(api, finding_id, csrf, target=target)
        assert response.status_code == 409, target
    assert await _state_events(engine, finding_id) == 0


async def test_ak_07_3_planning_without_measure_is_422(api: Api) -> None:
    finding_id = await api.first_finding_id()
    csrf = await api.sign_in()
    response = await _post(api, finding_id, csrf, target="remediation_planned")
    assert response.status_code == 422
    assert response.json()["field"] == "measure"
    ok = await _post(api, finding_id, csrf, target="remediation_planned", measure="update_direct")
    assert ok.json()["state"] == "remediation_planned"


async def test_linking_a_pull_request_makes_change_proposed(api: Api) -> None:
    finding_id = await api.first_finding_id()
    csrf = await api.sign_in()
    await _post(api, finding_id, csrf, target="remediation_planned", measure="manual")
    response = await _post(api, finding_id, csrf, target="change_proposed", pull_request=12)
    assert response.json()["state"] == "change_proposed"


async def test_ak_08_1_accepted_risk_needs_reason_and_expiry_within_180_days(
    api: Api, engine: AsyncEngine
) -> None:
    finding_id = await api.first_finding_id()
    csrf = await api.sign_in()
    today = date(2026, 12, 12)
    cases = [
        ({"expires_on": str(today + timedelta(days=30))}, "reason"),
        ({"reason": "Not reachable"}, "expires_on"),
        ({"reason": "Not reachable", "expires_on": str(today + timedelta(days=181))}, "expires_on"),
    ]
    for body, field in cases:
        response = await _post(api, finding_id, csrf, target="accepted_risk", **body)
        assert response.status_code == 422, body
        assert response.json()["field"] == field
    ok = await _post(
        api,
        finding_id,
        csrf,
        target="accepted_risk",
        reason="Not reachable",
        expires_on=str(today + timedelta(days=180)),
    )
    assert ok.status_code == 200
    async with engine.connect() as conn:
        decision = (await conn.execute(select(risk_decisions))).mappings().one()
    assert decision["kind"] == "accepted_risk"
    assert decision["expires_on"] == today + timedelta(days=180)


async def test_ak_08_2_false_positive_needs_reason(api: Api) -> None:
    finding_id = await api.first_finding_id()
    csrf = await api.sign_in()
    response = await _post(api, finding_id, csrf, target="false_positive", reason="   ")
    assert response.status_code == 422
    ok = await _post(api, finding_id, csrf, target="false_positive", reason="Test only")
    assert ok.json() == {"state": "false_positive", "allowed_targets": []}


async def test_ak_07_6_repository_without_own_installation_is_403(api: Api) -> None:
    (api.folder / "other").mkdir()
    (api.folder / "other" / "npm").mkdir()
    (api.folder / "demo" / "npm" / "package-lock.json").replace(
        api.folder / "other" / "npm" / "package-lock.json"
    )
    scan = await api.scan("https://github.com/other/npm")
    page = await api.client.get(f"/api/v1/scans/{scan['id']}/findings")
    finding_id = page.json()["items"][0]["id"]
    csrf = await api.sign_in()
    response = await _post(api, finding_id, csrf, target="triaged")
    assert response.status_code == 403
    assert response.json()["code"] == "installation_required"


async def test_transition_needs_session_and_csrf(api: Api) -> None:
    finding_id = await api.first_finding_id()
    anonymous = await _post(api, finding_id, "x", target="triaged")
    assert anonymous.status_code == 401
    await api.sign_in()
    no_csrf = await api.client.post(
        f"/api/v1/findings/{finding_id}/transitions", json={"target": "triaged"}
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["code"] == "csrf_failed"


async def test_unknown_finding_is_404(api: Api) -> None:
    csrf = await api.sign_in()
    response = await _post(api, 999_999, csrf, target="triaged")
    assert response.status_code == 404
