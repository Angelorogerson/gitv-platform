"""GitHub App adapter: sign-in and installations (AP-5.5, AP-5.6, SEC-01, SEC-05).

The App does not exist yet (step 31), so the answers are constructed from GitHub's REST
documentation instead of recorded. Replace them with recordings once the App is installed.
"""

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
import pytest
import respx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from gitv.adapters.github.app import GitHubApp, GitHubOAuth
from gitv.domain.repository.ref import RepoRef
from gitv.ports.identity import LoginFailedError

REDIRECT = "https://gitv.example/api/v1/auth/callback"
NOW = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def key_pair() -> tuple[str, rsa.RSAPublicKey]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    return pem, key.public_key()


def test_authorize_url_points_to_github_with_state() -> None:
    oauth = GitHubOAuth(httpx.AsyncClient(), "Iv1.client", "secret")
    url = urlsplit(oauth.authorize_url("s1", REDIRECT))
    assert (url.scheme, url.hostname, url.path) == ("https", "github.com", "/login/oauth/authorize")
    query = parse_qs(url.query)
    assert query == {"client_id": ["Iv1.client"], "redirect_uri": [REDIRECT], "state": ["s1"]}
    assert "secret" not in url.query


@respx.mock
async def test_identify_exchanges_code_and_reads_user() -> None:
    exchange = respx.post("https://github.com/login/oauth/access_token").respond(
        200, json={"access_token": "ghu_user", "token_type": "bearer"}
    )
    user = respx.get("https://api.github.com/user").respond(200, json={"id": 42, "login": "alice"})
    async with httpx.AsyncClient() as client:
        result = await GitHubOAuth(client, "Iv1.client", "secret").identify("c0de", REDIRECT)
    assert (result.github_id, result.login) == (42, "alice")
    assert parse_qs(exchange.calls[0].request.content.decode())["code"] == ["c0de"]
    assert user.calls[0].request.headers["authorization"] == "Bearer ghu_user"


@respx.mock
async def test_rejected_code_is_login_failed() -> None:
    respx.post("https://github.com/login/oauth/access_token").respond(
        200, json={"error": "bad_verification_code"}
    )
    async with httpx.AsyncClient() as client:
        with pytest.raises(LoginFailedError):
            await GitHubOAuth(client, "id", "secret").identify("old", REDIRECT)


@respx.mock
async def test_installation_account_signs_with_app_jwt(
    key_pair: tuple[str, rsa.RSAPublicKey],
) -> None:
    pem, public = key_pair
    route = respx.get("https://api.github.com/repos/demo/npm/installation").respond(
        200, json={"id": 7, "account": {"id": 42, "login": "alice"}}
    )
    async with httpx.AsyncClient() as client:
        app = GitHubApp(client, "123", pem)
        assert await app.installation_account(RepoRef("demo", "npm")) == 42
    token = route.calls[0].request.headers["authorization"].removeprefix("Bearer ")
    claims = jwt.decode(token, public, algorithms=["RS256"])  # type: ignore[arg-type]
    assert claims["iss"] == "123"
    assert claims["exp"] - claims["iat"] <= 600


@respx.mock
async def test_repository_without_installation_has_no_account(
    key_pair: tuple[str, rsa.RSAPublicKey],
) -> None:
    respx.get("https://api.github.com/repos/other/repo/installation").respond(404)
    async with httpx.AsyncClient() as client:
        assert (
            await GitHubApp(client, "1", key_pair[0]).installation_account(RepoRef("other", "repo"))
            is None
        )


@respx.mock
async def test_installation_token_is_cached_until_shortly_before_expiry(
    key_pair: tuple[str, rsa.RSAPublicKey],
) -> None:
    expires = (NOW + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    route = respx.post("https://api.github.com/app/installations/7/access_tokens").respond(
        201, json={"token": "ghs_one", "expires_at": expires}
    )
    async with httpx.AsyncClient() as client:
        app = GitHubApp(client, "1", key_pair[0])
        assert await app.installation_token(7, NOW) == "ghs_one"
        assert await app.installation_token(7, NOW + timedelta(minutes=50)) == "ghs_one"
        assert route.call_count == 1
        await app.installation_token(7, NOW + timedelta(minutes=56))
        assert route.call_count == 2
