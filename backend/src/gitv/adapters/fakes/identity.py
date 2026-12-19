"""Sign-in and installation stand-ins for development and E2E (ADR-0009). Refused in production.

``FakeIdentity`` sends the browser straight back to the callback with a fixed code, so the
whole flow (state cookie, session, CSRF) runs without GitHub. ``FakeInstallations`` treats
the listed owners as installed for the fake user.
"""

from urllib.parse import urlencode

from gitv.domain.repository.ref import RepoRef
from gitv.ports.identity import GitHubUser, LoginFailedError

FAKE_CODE = "fake-code"
FAKE_GITHUB_ID = 1_000_001


class FakeIdentity:
    def __init__(self, login: str, github_id: int = FAKE_GITHUB_ID) -> None:
        self.user = GitHubUser(github_id=github_id, login=login)

    def authorize_url(self, state: str, redirect_uri: str) -> str:
        return f"{redirect_uri}?{urlencode({'code': FAKE_CODE, 'state': state})}"

    async def identify(self, code: str, redirect_uri: str) -> GitHubUser:
        del redirect_uri
        if code != FAKE_CODE:
            raise LoginFailedError("unknown code")
        return self.user


class FakeInstallations:
    def __init__(self, owners: set[str], account_id: int = FAKE_GITHUB_ID) -> None:
        self._owners = {o.lower() for o in owners}
        self._account = account_id

    async def installation_account(self, ref: RepoRef) -> int | None:
        return self._account if ref.owner.lower() in self._owners else None
