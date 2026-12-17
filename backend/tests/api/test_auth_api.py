"""Sign-in, sessions and CSRF (AP-5.5, US-06 AK-06.1 to AK-06.5, SEC-07)."""

from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.postgres.tables import sessions
from tests.api.conftest import FAKE_LOGIN, Api


def _cookie_attributes(header: str) -> dict[str, str]:
    cookie = SimpleCookie()
    cookie.load(header)
    morsel = next(iter(cookie.values()))
    return {k: str(v) for k, v in morsel.items() if v}


async def test_ak_06_1_sign_in_gives_session_and_me_names_login(api: Api) -> None:
    await api.sign_in()
    me = await api.client.get("/api/v1/me")
    assert me.status_code == 200
    assert me.json()["login"] == FAKE_LOGIN
    assert len(me.json()["csrf_token"]) >= 40


async def test_login_redirect_carries_state_and_sets_state_cookie(api: Api) -> None:
    start = await api.client.get("/api/v1/auth/login")
    assert start.status_code == 302
    query = parse_qs(urlsplit(start.headers["location"]).query)
    assert query["state"][0] == api.client.cookies.get("gitv_oauth_state")
    assert len(query["state"][0]) >= 40


async def test_ak_06_2_wrong_state_is_rejected(api: Api) -> None:
    start = await api.client.get("/api/v1/auth/login")
    location = start.headers["location"].replace("state=", "state=x")
    back = await api.client.get(location)
    assert back.status_code == 400
    assert back.json()["code"] == "invalid_state"
    assert (await api.client.get("/api/v1/me")).status_code == 401


async def test_callback_without_state_cookie_is_rejected(api: Api) -> None:
    back = await api.client.get("/api/v1/auth/callback?code=fake-code&state=abc")
    assert back.status_code == 400
    assert back.json()["code"] == "invalid_state"


async def test_wrong_code_is_rejected(api: Api) -> None:
    start = await api.client.get("/api/v1/auth/login")
    back = await api.client.get(start.headers["location"].replace("fake-code", "other"))
    assert back.status_code == 400
    assert back.json()["code"] == "login_failed"


async def test_ak_06_3_session_cookie_attributes(api: Api) -> None:
    start = await api.client.get("/api/v1/auth/login")
    back = await api.client.get(start.headers["location"])
    header = next(h for h in back.headers.get_list("set-cookie") if h.startswith("gitv_session="))
    attributes = _cookie_attributes(header)
    assert attributes["httponly"] == "True"
    assert attributes["secure"] == "True"
    assert attributes["samesite"].lower() == "lax"
    assert attributes["max-age"] == str(8 * 3600)


async def test_session_id_is_stored_only_as_hash(api: Api, engine: AsyncEngine) -> None:
    await api.sign_in()
    token = api.client.cookies.get("gitv_session")
    assert token
    async with engine.connect() as conn:
        stored = (await conn.execute(select(sessions.c.id_hash))).scalars().all()
    assert len(stored) == 1
    assert stored[0] != token
    assert len(stored[0]) == 64


async def test_next_path_is_followed_only_for_local_paths(api: Api) -> None:
    for wanted, expected in (("/findings/3", "/findings/3"), ("//evil.example", "/")):
        api.client.cookies.clear()
        start = await api.client.get("/api/v1/auth/login", params={"next": wanted})
        back = await api.client.get(start.headers["location"])
        assert back.headers["location"] == expected


async def test_ak_06_4_logout_needs_csrf_header(api: Api) -> None:
    csrf = await api.sign_in()
    without = await api.client.post("/api/v1/auth/logout")
    assert without.status_code == 403
    assert without.json()["code"] == "csrf_failed"
    wrong = await api.client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf + "x"})
    assert wrong.status_code == 403


async def test_ak_06_4_writing_call_without_session_is_401(api: Api) -> None:
    response = await api.client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": "x"})
    assert response.status_code == 401
    assert response.json()["code"] == "not_authenticated"
    assert response.json()["login_available"] is True


async def test_ak_06_5_logout_ends_session(api: Api) -> None:
    csrf = await api.sign_in()
    token = api.client.cookies.get("gitv_session")
    out = await api.client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert out.status_code == 204
    api.client.cookies.set("gitv_session", token or "", domain="test")
    assert (await api.client.get("/api/v1/me")).status_code == 401


async def test_expired_session_is_rejected(api: Api, clock: object) -> None:
    from datetime import timedelta

    await api.sign_in()
    clock.current += timedelta(hours=8, seconds=1)  # type: ignore[attr-defined]
    assert (await api.client.get("/api/v1/me")).status_code == 401


async def test_session_status_never_fails_and_names_the_user(api: Api) -> None:
    visitor = await api.client.get("/api/v1/auth/session")
    assert visitor.status_code == 200
    assert visitor.json() == {
        "authenticated": False,
        "login_available": True,
        "login": None,
        "csrf_token": None,
    }
    csrf = await api.sign_in()
    signed_in = (await api.client.get("/api/v1/auth/session")).json()
    assert (signed_in["authenticated"], signed_in["login"], signed_in["csrf_token"]) == (
        True,
        FAKE_LOGIN,
        csrf,
    )
