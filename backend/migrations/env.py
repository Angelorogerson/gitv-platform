"""Alembic environment. The database URL comes from GITV_DATABASE_URL or -x url=..."""

from alembic import context
from sqlalchemy import create_engine, pool

from gitv.adapters.postgres.db import sqlalchemy_url, with_tls
from gitv.config import get_settings


def database_url() -> str:
    url = context.get_x_argument(as_dictionary=True).get("url") or get_settings().database_url
    if not url:
        raise RuntimeError("GITV_DATABASE_URL is not set")
    return sqlalchemy_url(with_tls(url))


def run_migrations_online() -> None:
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=None)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
