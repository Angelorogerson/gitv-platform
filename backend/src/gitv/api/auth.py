"""Sign-in with GitHub, sessions and CSRF (AP-5.5, 11 section 3, SEC-07, US-06).

- ``state``: random value in a short-lived cookie, compared with the callback's query
  (AK-06.2). The cookie is ``SameSite=Lax``, so it comes along on the top-level redirect
  back from GitHub.
- Session cookie ``gitv_session``: ``HttpOnly``, ``Secure``, ``SameSite=Lax``, 8 hours
  (AK-06.3). Browsers treat ``http://localhost`` as secure, so local runs work too.
- CSRF: every writing call sends the session's token in ``X-CSRF-Token``; ``GET /me`` hands
  it to the frontend (AK-06.4). Comparison in constant time.
"""

import hmac
import secrets
from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from gitv.adapters.postgres.accounts import SESSION_LIFETIME, PostgresAccounts, SessionInfo
from gitv.api.container import Container, get_container
from gitv.api.problems import ProblemError
from gitv.ports.identity import LoginFailedError

SESSION_COOKIE = "gitv_session"
STATE_COOKIE = "gitv_oauth_state"
NEXT_COOKIE = "gitv_oauth_next"
CSRF_HEADER = "X-CSRF-Token"
STATE_MAX_AGE = 600
AUTH_PATH = "/api/v1/auth"

router = APIRouter(prefix="/api/v1")
Deps = Annotated[Container, Depends(get_container)]


class MeOut(BaseModel):
    login: str
    csrf_token: str


class SessionOut(BaseModel):
    """Answer of GET /auth/session: always 200, so visitors cause no error in the console."""

    authenticated: bool
    login_available: bool
    login: str | None = None
    csrf_token: str | None = None


@dataclass(frozen=True, slots=True)
class Session:
    token: str
    info: SessionInfo


def _accounts(deps: Container) -> PostgresAccounts:
    if deps.accounts is None:
        raise ProblemError(503, "login_unavailable", "Sign-in is not configured")
    return deps.accounts


def _redirect_uri(request: Request, deps: Container) -> str:
    base = deps.settings.public_url or str(request.base_url).rstrip("/")
    return f"{base.rstrip('/')}{AUTH_PATH}/callback"


def _safe_next(value: str | None) -> str:
    """Only local paths, so the callback cannot be used as an open redirect."""
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return "/"


async def current_session(request: Request, deps: Deps) -> Session:
    token = request.cookies.get(SESSION_COOKIE)
    info = None
    if token and deps.accounts is not None:
        info = await deps.accounts.session(token, deps.clock.now())
    if token is None or info is None:
        raise ProblemError(
            401,
            "not_authenticated",
            "Sign in with GitHub first",
            login_available=deps.identity is not None and deps.accounts is not None,
        )
    return Session(token, info)


async def writing_session(
    request: Request, session: Annotated[Session, Depends(current_session)]
) -> Session:
    sent = request.headers.get(CSRF_HEADER, "")
    if not sent or not hmac.compare_digest(sent, session.info.csrf_token):
        raise ProblemError(403, "csrf_failed", "Missing or wrong CSRF token")
    return session


SessionDep = Annotated[Session, Depends(current_session)]
WritingSession = Annotated[Session, Depends(writing_session)]


def _cookie(response: Response, name: str, value: str, max_age: int, path: str = "/") -> None:
    response.set_cookie(
        name, value, max_age=max_age, path=path, httponly=True, secure=True, samesite="lax"
    )


@router.get("/auth/login", status_code=302, tags=["auth"])
async def login(
    request: Request, deps: Deps, next_path: Annotated[str | None, Query(alias="next")] = None
) -> RedirectResponse:
    if deps.identity is None or deps.accounts is None:
        raise ProblemError(503, "login_unavailable", "Sign-in is not configured")
    state = secrets.token_urlsafe(32)
    response = RedirectResponse(
        deps.identity.authorize_url(state, _redirect_uri(request, deps)), status_code=302
    )
    _cookie(response, STATE_COOKIE, state, STATE_MAX_AGE, AUTH_PATH)
    _cookie(response, NEXT_COOKIE, _safe_next(next_path), STATE_MAX_AGE, AUTH_PATH)
    return response


@router.get("/auth/callback", status_code=302, tags=["auth"])
async def callback(
    request: Request,
    deps: Deps,
    code: Annotated[str, Query(max_length=200)] = "",
    state: Annotated[str, Query(max_length=200)] = "",
) -> RedirectResponse:
    accounts = _accounts(deps)
    if deps.identity is None:
        raise ProblemError(503, "login_unavailable", "Sign-in is not configured")
    expected = request.cookies.get(STATE_COOKIE, "")
    if not state or not expected or not hmac.compare_digest(state, expected):
        raise ProblemError(400, "invalid_state", "Sign-in state does not match; start again")
    if not code:
        raise ProblemError(400, "login_failed", "GitHub did not send a code")
    try:
        user = await deps.identity.identify(code, _redirect_uri(request, deps))
    except LoginFailedError as exc:
        raise ProblemError(400, "login_failed", str(exc)) from exc
    session = await accounts.sign_in(user, deps.clock.now())
    response = RedirectResponse(_safe_next(request.cookies.get(NEXT_COOKIE)), status_code=302)
    _cookie(response, SESSION_COOKIE, session.token, int(SESSION_LIFETIME.total_seconds()))
    response.delete_cookie(STATE_COOKIE, path=AUTH_PATH)
    response.delete_cookie(NEXT_COOKIE, path=AUTH_PATH)
    return response


@router.post("/auth/logout", status_code=204, tags=["auth"])
async def logout(session: WritingSession, deps: Deps) -> Response:
    await _accounts(deps).sign_out(session.token)
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="lax")
    return response


@router.get("/auth/session", response_model=SessionOut, tags=["auth"])
async def session_status(request: Request, deps: Deps) -> SessionOut:
    available = deps.identity is not None and deps.accounts is not None
    token = request.cookies.get(SESSION_COOKIE)
    if token and deps.accounts is not None:
        info = await deps.accounts.session(token, deps.clock.now())
        if info is not None:
            return SessionOut(
                authenticated=True,
                login_available=available,
                login=info.login,
                csrf_token=info.csrf_token,
            )
    return SessionOut(authenticated=False, login_available=available)


@router.get("/me", response_model=MeOut, tags=["auth"])
async def me(session: SessionDep) -> MeOut:
    return MeOut(login=session.info.login, csrf_token=session.info.csrf_token)
