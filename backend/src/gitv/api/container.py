"""Wiring of adapters for the API (composition root)."""

from dataclasses import dataclass

from fastapi import Request

from gitv.adapters.postgres.accounts import PostgresAccounts
from gitv.adapters.postgres.read_model import PostgresRateLimiter, PostgresReadModel
from gitv.adapters.postgres.remediations import PostgresRemediations
from gitv.adapters.postgres.states import PostgresFindingStates
from gitv.config import Settings
from gitv.ports.clock import Clock
from gitv.ports.identity import IdentityProvider, InstallationDirectory
from gitv.ports.remediation_host import RemediationHost
from gitv.ports.repository_host import RepositoryHost
from gitv.ports.store import Store


@dataclass(slots=True)
class Container:
    settings: Settings
    host: RepositoryHost
    store: Store
    read: PostgresReadModel
    limiter: PostgresRateLimiter
    clock: Clock
    # Stage B (AP-5.5, AP-5.6). None means the feature is not configured.
    accounts: PostgresAccounts | None = None
    states: PostgresFindingStates | None = None
    identity: IdentityProvider | None = None
    installations: InstallationDirectory | None = None
    # Stage B (AP-6.4 to AP-6.6): writing through the GitV App.
    remediations: PostgresRemediations | None = None
    writer: RemediationHost | None = None


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container
