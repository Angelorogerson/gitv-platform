"""System state changes after scans through the real store (04 Phase 5 Tor, AK-07.4, 07.5, 08.3)."""

import shutil
from datetime import timedelta

from tests.api.conftest import Api
from tests.conftest import FixedClock


async def _states(api: Api, scan_id: object) -> dict[str, str]:
    page = (await api.client.get(f"/api/v1/scans/{scan_id}/findings?limit=100")).json()
    result = {}
    for item in page["items"]:
        detail = (await api.client.get(f"/api/v1/findings/{item['id']}")).json()
        result[detail["advisory"]["display_id"]] = detail["state"]
    return result


async def test_ak_07_5_and_07_4_gone_then_back(api: Api) -> None:
    first = await api.scan()
    ids = list(await _states(api, first["id"]))
    lockfile = api.folder / "demo" / "npm" / "package-lock.json"
    shutil.move(lockfile, api.folder / "lock.bak")
    (api.folder / "demo" / "npm" / "package.json").write_text('{"name": "empty"}')
    (api.folder / "demo" / "npm" / "package-lock.json").write_text(
        '{"name": "empty", "lockfileVersion": 3, "packages": {"": {"name": "empty"}}}'
    )
    await api.scan()
    page = (await api.client.get(f"/api/v1/scans/{first['id']}/findings?limit=100")).json()
    detail = (await api.client.get(f"/api/v1/findings/{page['items'][0]['id']}")).json()
    assert detail["state"] == "fixed"
    last = detail["history"][-1]
    assert (last["actor"], last["reason"]) == ("system", "not confirmed by CI")

    shutil.move(api.folder / "lock.bak", lockfile)
    (api.folder / "demo" / "npm" / "package.json").unlink()
    (api.folder / "demo" / "npm" / "README.md").write_text("revert is a new commit")
    third = await api.scan()
    states = await _states(api, third["id"])
    assert set(states) == set(ids)
    assert set(states.values()) == {"open"}


async def test_ak_08_3_expired_risk_is_open_after_next_scan(api: Api, clock: FixedClock) -> None:
    finding_id = await api.first_finding_id()
    csrf = await api.sign_in()
    expires = (clock.current + timedelta(days=30)).date().isoformat()
    accepted = await api.client.post(
        f"/api/v1/findings/{finding_id}/transitions",
        json={"target": "accepted_risk", "reason": "Not reachable", "expires_on": expires},
        headers={"X-CSRF-Token": csrf},
    )
    assert accepted.json()["state"] == "accepted_risk"

    clock.current += timedelta(days=31)
    (api.folder / "demo" / "npm" / "README.md").write_text("new commit")
    await api.scan()
    detail = (await api.client.get(f"/api/v1/findings/{finding_id}")).json()
    assert detail["state"] == "open"
    assert detail["history"][-1]["refs"]["event"] == "risk_expired"
