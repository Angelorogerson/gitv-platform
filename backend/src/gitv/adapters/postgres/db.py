"""Database engine and URL handling (psycopg 3 for sync and async)."""

import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

_ROLE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def sqlalchemy_url(url: str) -> str:
    """postgresql://... (Neon, Compose) -> postgresql+psycopg://..."""
    for prefix in ("postgresql+psycopg://", "postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    raise ValueError("unsupported database URL")


_SAFE_SSL = {"require", "verify-ca", "verify-full"}
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}


def with_tls(url: str) -> str:
    """TLS is mandatory outside local hosts (AP-7.3, SEC-05).

    Without ``sslmode`` the URL gets ``sslmode=require``; a weaker mode (``disable``,
    ``allow``, ``prefer``) is refused, because the connection could fall back to plain text.
    Local hosts (Compose, tests) are left as they are.
    """
    parts = urlsplit(url)
    if (parts.hostname or "") in _LOCAL_HOSTS:
        return url
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    mode = query.get("sslmode")
    if mode is None:
        query["sslmode"] = "require"
        return urlunsplit(parts._replace(query=urlencode(query)))
    if mode not in _SAFE_SSL:
        raise ValueError(f"sslmode={mode} is not allowed: the database needs TLS")
    return url


def create_engine(url: str, role: str | None = None) -> AsyncEngine:
    """Engine for the application; with ``role`` every connection runs ``SET ROLE`` first.

    The role (``gitv_app``, migration 0003) may only read and append on ``audit_events``
    (SEC-09). ``SET ROLE`` runs outside a transaction, so a rollback does not undo it.
    """
    engine = create_async_engine(sqlalchemy_url(with_tls(url)), pool_pre_ping=True, pool_size=5)
    if role is not None:
        if not _ROLE.match(role):
            raise ValueError("invalid database role name")

        @event.listens_for(engine.sync_engine, "connect")
        def _set_role(dbapi_connection: Any, _record: Any) -> None:
            dbapi_connection.autocommit = True
            cursor = dbapi_connection.cursor()
            cursor.execute(f"SET ROLE {role}")
            cursor.close()
            dbapi_connection.autocommit = False

    return engine
