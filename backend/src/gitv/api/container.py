"""Wiring of adapters for the API (composition root)."""

from dataclasses import dataclass

from fastapi import Request

from gitv.adapters.postgres.read_model import PostgresRateLimiter, PostgresReadModel
from gitv.config import Settings
from gitv.ports.clock import Clock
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


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container
