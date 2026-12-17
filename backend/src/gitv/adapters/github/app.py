"""GitHub App: user sign-in (AP-5.5) and installation lookups (AP-5.6, AP-6.4).

- Sign-in is the App's user authorization (OAuth web flow, ADR-0011). Only two hosts are
  used: ``github.com`` for the authorize page and the code exchange, ``api.github.com`` for
  everything else (SEC-01, extended for sign-in; recorded in 12 as B-18).
- The user token reads ``/user`` once and is dropped (SEC-05).
- App requests are signed with a JWT (RS256, 9 minutes); installation tokens live only in
  memory and are renewed five minutes before they expire (SEC-05).
"""

import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import quote, urlencode

import httpx
import jwt

from gitv.adapters.github.client import API_VERSION, BASE_URL
from gitv.domain.repository.ref import RepoRef
from gitv.ports.identity import GitHubUser, LoginFailedError
from gitv.ports.repository_host import RepositoryHostUnavailableError

WEB_URL = "https://github.com"
JWT_LIFETIME_SECONDS = 9 * 60  # GitHub allows at most 10 minutes
TOKEN_RENEW_BEFORE = timedelta(minutes=5)


def _headers(token: str | None = None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": "gitv",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


class GitHubOAuth:
    """IdentityProvider for the GitHub App's user authorization."""

    def __init__(self, client: httpx.AsyncClient, client_id: str, client_secret: str) -> None:
        self._client = client
        self._client_id = client_id
        self._client_secret = client_secret

    def authorize_url(self, state: str, redirect_uri: str) -> str:
        query = urlencode(
            {"client_id": self._client_id, "redirect_uri": redirect_uri, "state": state}
        )
        return f"{WEB_URL}/login/oauth/authorize?{query}"

    async def identify(self, code: str, redirect_uri: str) -> GitHubUser:
        try:
            exchange = await self._client.post(
                f"{WEB_URL}/login/oauth/access_token",
                data={
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "code": code,
                    "redirect_uri": redirect_uri,
                },
                headers={"Accept": "application/json", "User-Agent": "gitv"},
            )
            token = exchange.json().get("access_token") if exchange.status_code == 200 else None
            if not token:
                raise LoginFailedError("GitHub did not accept the sign-in code")
            user = await self._client.get(f"{BASE_URL}/user", headers=_headers(str(token)))
        except (httpx.HTTPError, ValueError) as exc:
            raise LoginFailedError("GitHub is not reachable") from exc
        if user.status_code != 200:
            raise LoginFailedError("GitHub did not return the user")
        data = user.json()
        return GitHubUser(github_id=int(data["id"]), login=str(data["login"]))


@dataclass(slots=True)
class _Token:
    value: str
    expires_at: datetime


class GitHubApp:
    """App-level requests: who owns an installation, installation tokens."""

    def __init__(self, client: httpx.AsyncClient, app_id: str, private_key: str) -> None:
        self._client = client
        self._app_id = app_id
        self._private_key = private_key
        self._tokens: dict[int, _Token] = {}

    def _jwt(self) -> str:
        now = int(time.time())
        payload = {"iat": now - 60, "exp": now + JWT_LIFETIME_SECONDS, "iss": self._app_id}
        return jwt.encode(payload, self._private_key, algorithm="RS256")

    async def _installation(self, ref: RepoRef) -> dict[str, object] | None:
        path = f"/repos/{quote(ref.owner, safe='')}/{quote(ref.name, safe='')}/installation"
        try:
            response = await self._client.get(f"{BASE_URL}{path}", headers=_headers(self._jwt()))
        except httpx.HTTPError as exc:
            raise RepositoryHostUnavailableError("GitHub is not reachable") from exc
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise RepositoryHostUnavailableError(f"GitHub answered {response.status_code}")
        data: dict[str, object] = response.json()
        return data

    async def installation_account(self, ref: RepoRef) -> int | None:
        data = await self._installation(ref)
        if data is None:
            return None
        account = data.get("account")
        return int(account["id"]) if isinstance(account, dict) else None

    async def installation_id(self, ref: RepoRef) -> int | None:
        data = await self._installation(ref)
        return None if data is None else int(str(data["id"]))

    async def installation_token(self, installation_id: int, now: datetime) -> str:
        cached = self._tokens.get(installation_id)
        if cached and cached.expires_at - TOKEN_RENEW_BEFORE > now:
            return cached.value
        url = f"{BASE_URL}/app/installations/{installation_id}/access_tokens"
        try:
            response = await self._client.post(url, headers=_headers(self._jwt()))
        except httpx.HTTPError as exc:
            raise RepositoryHostUnavailableError("GitHub is not reachable") from exc
        if response.status_code != 201:
            raise RepositoryHostUnavailableError(f"GitHub answered {response.status_code}")
        data = response.json()
        expires = datetime.fromisoformat(str(data["expires_at"]).replace("Z", "+00:00"))
        token = _Token(str(data["token"]), expires.astimezone(UTC))
        self._tokens[installation_id] = token
        return token.value
