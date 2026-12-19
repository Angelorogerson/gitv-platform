"""users, sessions (AP-5.5) and risk_decisions (AP-5.6), 10 section 2 and 8

- sessions.id_hash is the SHA-256 of the cookie value; the value itself is never stored
  (DS-03, SEC-07). The CSRF token belongs to the session (synchronizer token).
- risk_decisions keeps the reason and expiry of Accepted Risk and the reason of
  False Positive; the audit trail records the same change (FR-RA-01).
- gitv_app gets its rights from the default privileges of migration 0003.

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("github_id", sa.BigInteger, nullable=False, unique=True),
        sa.Column("login", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "sessions",
        sa.Column("id_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.BigInteger, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("csrf_token", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sessions_expires_at", "sessions", ["expires_at"])
    op.create_table(
        "risk_decisions",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("finding_id", sa.BigInteger, sa.ForeignKey("findings.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("expires_on", sa.Date),
        sa.Column("user_id", sa.BigInteger, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('accepted_risk', 'false_positive')", name="ck_risk_kind"),
    )
    op.create_index("ix_risk_decisions_finding", "risk_decisions", ["finding_id"])


def downgrade() -> None:
    op.drop_table("risk_decisions")
    op.drop_table("sessions")
    op.drop_table("users")
