"""Table definitions (SQLAlchemy Core). Migrations in backend/migrations are the source."""

from sqlalchemy import Column, DateTime, MetaData, String, Table
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData()

advisories = Table(
    "advisories",
    metadata,
    Column("osv_id", String(100), primary_key=True),
    Column("modified", String(40), nullable=False),
    Column("payload", JSONB, nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
)
