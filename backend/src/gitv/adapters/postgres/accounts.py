"""Users and server-side sessions (AP-5.5, SEC-07, DS-03).

The session cookie carries a random value of 32 bytes; the table stores only its SHA-256.
A session lasts 8 hours and is not extended. Expired sessions are deleted when a new
session is created, so the table does not grow without bound.
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv.adapters.postgres.tables import sessions, users
from gitv.ports.identity import GitHubUser

SESSION_LIFETIME = timedelta(hours=8)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class SessionInfo:
    user_id: int
    github_id: int
    login: str
    csrf_token: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class NewSession:
    token: str  # goes into the cookie, never stored
    info: SessionInfo


class PostgresAccounts:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def sign_in(self, user: GitHubUser, now: datetime) -> NewSession:
        token = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(32)
        expires = now + SESSION_LIFETIME
        async with self._engine.begin() as conn:
            user_id = int(
                await conn.scalar(
                    insert(users)
                    .values(github_id=user.github_id, login=user.login, created_at=now)
                    .on_conflict_do_update(
                        index_elements=[users.c.github_id], set_={"login": user.login}
                    )
                    .returning(users.c.id)
                )
            )
            await conn.execute(delete(sessions).where(sessions.c.expires_at <= now))
            await conn.execute(
                sessions.insert().values(
                    id_hash=_hash(token),
                    user_id=user_id,
                    csrf_token=csrf,
                    created_at=now,
                    expires_at=expires,
                )
            )
        return NewSession(token, SessionInfo(user_id, user.github_id, user.login, csrf, expires))

    async def session(self, token: str, now: datetime) -> SessionInfo | None:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    select(
                        sessions.c.user_id,
                        users.c.github_id,
                        users.c.login,
                        sessions.c.csrf_token,
                        sessions.c.expires_at,
                    )
                    .join(users, users.c.id == sessions.c.user_id)
                    .where(sessions.c.id_hash == _hash(token), sessions.c.expires_at > now)
                )
            ).first()
        if row is None:
            return None
        return SessionInfo(
            int(row.user_id),
            int(row.github_id),
            str(row.login),
            str(row.csrf_token),
            row.expires_at,
        )

    async def sign_out(self, token: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(delete(sessions).where(sessions.c.id_hash == _hash(token)))
