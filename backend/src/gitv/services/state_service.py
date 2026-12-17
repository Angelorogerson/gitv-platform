"""Change a finding's state on behalf of a signed-in user (AP-5.6, FR-RW-02, SEC-04).

Order of checks: the finding exists; its repository's App installation belongs to the user
(asked at GitHub, AK-07.6); the transition is allowed; its required fields are present.
"""

from dataclasses import dataclass
from datetime import date

from gitv.adapters.postgres.states import FindingState, PostgresFindingStates
from gitv.domain.errors import GitvError
from gitv.domain.remediation.workflow import (
    USER_EVENT_FOR_TARGET,
    Actor,
    Context,
    Measure,
    State,
    transition,
    user_targets,
)
from gitv.domain.repository.ref import RepoRef
from gitv.ports.clock import Clock
from gitv.ports.identity import InstallationDirectory


class FindingNotFoundError(GitvError):
    code = "not_found"
    status = 404


class TargetNotSelectableError(GitvError):
    """Target state that only the system or a linked pull request can set (API: 409)."""

    code = "invalid_transition"
    status = 409


class InstallationRequiredError(GitvError):
    """The repository has no installation of the GitV App that belongs to the user (403)."""

    code = "installation_required"
    status = 403


@dataclass(frozen=True, slots=True)
class SignedInUser:
    user_id: int
    github_id: int
    login: str


@dataclass(frozen=True, slots=True)
class StateChange:
    target: State
    measure: Measure | None = None
    reason: str | None = None
    expires_on: date | None = None
    pull_request: int | None = None


@dataclass(frozen=True, slots=True)
class StateResult:
    state: State
    allowed_targets: tuple[State, ...]


def actor_label(login: str) -> str:
    return f"user:{login}"


class FindingStateService:
    def __init__(
        self,
        states: PostgresFindingStates,
        installations: InstallationDirectory,
        clock: Clock,
    ) -> None:
        self._states = states
        self._installations = installations
        self._clock = clock

    async def ensure_owner(self, finding: FindingState, user: SignedInUser) -> None:
        account = await self._installations.installation_account(
            RepoRef(finding.owner, finding.name)
        )
        if account is None or account != user.github_id:
            raise InstallationRequiredError(
                "Changing this finding needs the GitV App installed on a repository you own"
            )

    async def change(self, finding_id: int, user: SignedInUser, change: StateChange) -> StateResult:
        finding = await self._states.load(finding_id)
        if finding is None:
            raise FindingNotFoundError("Finding not found")
        await self.ensure_owner(finding, user)
        event = USER_EVENT_FOR_TARGET.get(change.target)
        if event is None:  # reached only through a pull request or the system (FR-RW-02)
            raise TargetNotSelectableError(
                f"{change.target.value} cannot be chosen by a user from {finding.state.value}"
            )
        now = self._clock.now()
        result = transition(
            finding.state,
            event,
            Context(
                actor=Actor.USER,
                today=now.date(),
                measure=change.measure,
                reason=change.reason,
                expires_on=change.expires_on,
                pull_request=change.pull_request,
            ),
        )
        await self._states.apply(finding, result, actor_label(user.login), user.user_id, now)
        return StateResult(result.new_state, user_targets(result.new_state))
