"""repositories, scans, components, findings, occurrences, audit_events, rate_limits (AP-3.1)

Decisions for OP-12 (12.12.2026), recorded in 10:
- scans.status is the life cycle (queued, running, finished); scans.outcome is the result.
- components.optional and components.unparsable are booleans.
- audit_events cannot be changed or deleted: a trigger rejects UPDATE and DELETE.

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "repositories",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("owner", sa.String(100), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("default_branch", sa.String(255), nullable=False),
        sa.Column("installation_id", sa.BigInteger, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
    )
    op.create_index(
        "uq_repositories_owner_name",
        "repositories",
        [sa.text("lower(owner)"), sa.text("lower(name)")],
        unique=True,
    )
    op.create_table(
        "scans",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("repository_id", sa.BigInteger, sa.ForeignKey("repositories.id"), nullable=False),
        sa.Column("commit_sha", sa.String(40), nullable=False),
        sa.Column("trigger", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("outcome", sa.String(40), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notices", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("lockfiles", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("unsupported", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("reset_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("gitv_version", sa.String(20), nullable=False),
        sa.CheckConstraint("status IN ('queued', 'running', 'finished')", name="ck_scans_status"),
        sa.CheckConstraint("trigger IN ('manual', 'verification')", name="ck_scans_trigger"),
    )
    op.create_index(
        "uq_scans_commit",
        "scans",
        ["repository_id", "commit_sha", "trigger"],
        unique=True,
        postgresql_where=sa.text(
            "outcome IS NULL OR outcome IN ('completed', 'no_supported_manifests')"
        ),
    )
    op.create_index("ix_scans_queue", "scans", ["status", "created_at"])
    op.create_table(
        "components",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("scan_id", sa.BigInteger, sa.ForeignKey("scans.id"), nullable=False),
        sa.Column("ecosystem", sa.String(10), nullable=False),
        sa.Column("name", sa.String(214), nullable=False),
        sa.Column("version", sa.String(255), nullable=False),
        sa.Column("purl", sa.Text, nullable=False),
        sa.Column("lockfile_path", sa.Text, nullable=False),
        sa.Column("is_direct", sa.Boolean, nullable=False),
        sa.Column("scope", sa.String(4), nullable=False),
        sa.Column("optional", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("unparsable", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("path", JSONB, nullable=False),
        sa.Column("other_paths_count", sa.Integer, nullable=False, server_default="0"),
        sa.CheckConstraint("scope IN ('prod', 'dev')", name="ck_components_scope"),
    )
    op.create_index("ix_components_scan", "components", ["scan_id"])
    op.create_table(
        "findings",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("repository_id", sa.BigInteger, sa.ForeignKey("repositories.id"), nullable=False),
        sa.Column("ecosystem", sa.String(10), nullable=False),
        sa.Column("package_name", sa.String(214), nullable=False),
        sa.Column("group_key", sa.String(100), nullable=False),
        sa.Column("aliases", JSONB, nullable=False),
        sa.Column("summary", sa.Text, nullable=False, server_default=""),
        sa.Column("state", sa.String(30), nullable=False, server_default="open"),
        sa.Column("severity", sa.String(10), nullable=False),
        sa.Column("severity_source", JSONB, nullable=False),
        sa.Column("cvss_score", sa.Numeric(3, 1), nullable=True),
        sa.Column("priority", sa.SmallInteger, nullable=False),
        sa.Column("first_seen_scan", sa.BigInteger, sa.ForeignKey("scans.id"), nullable=False),
        sa.Column("last_seen_scan", sa.BigInteger, sa.ForeignKey("scans.id"), nullable=False),
        sa.CheckConstraint("priority BETWEEN 1 AND 4", name="ck_findings_priority"),
        sa.UniqueConstraint(
            "repository_id", "ecosystem", "package_name", "group_key", name="uq_findings_identity"
        ),
    )
    op.create_table(
        "occurrences",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("finding_id", sa.BigInteger, sa.ForeignKey("findings.id"), nullable=False),
        sa.Column("scan_id", sa.BigInteger, sa.ForeignKey("scans.id"), nullable=False),
        sa.Column("component_id", sa.BigInteger, sa.ForeignKey("components.id"), nullable=False),
        sa.Column("fixed_version", sa.String(255), nullable=True),
        sa.Column("fix_available", sa.Boolean, nullable=False),
        sa.Column("priority", sa.SmallInteger, nullable=False),
        sa.Column("reasons", JSONB, nullable=False),
        sa.CheckConstraint("priority BETWEEN 1 AND 4", name="ck_occurrences_priority"),
    )
    op.create_index("ix_occurrences_scan", "occurrences", ["scan_id"])
    op.create_index("ix_occurrences_finding", "occurrences", ["finding_id"])
    op.create_table(
        "audit_events",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("repository_id", sa.BigInteger, sa.ForeignKey("repositories.id"), nullable=True),
        sa.Column("finding_id", sa.BigInteger, sa.ForeignKey("findings.id"), nullable=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor", sa.String(100), nullable=False),
        sa.Column("type", sa.String(40), nullable=False),
        sa.Column("old_value", sa.Text, nullable=True),
        sa.Column("new_value", sa.Text, nullable=True),
        sa.Column("reason", sa.Text, nullable=True),
        sa.Column("refs", JSONB, nullable=False),
        sa.Column("prev_hash", sa.String(64), nullable=True),
        sa.Column("hash", sa.String(64), nullable=False),
    )
    op.create_index("ix_audit_finding", "audit_events", ["finding_id"])
    op.execute(
        """
        CREATE FUNCTION gitv_audit_append_only() RETURNS trigger AS $$
        BEGIN
          RAISE EXCEPTION 'audit_events is append-only';
        END;
        $$ LANGUAGE plpgsql;
        CREATE TRIGGER audit_events_append_only BEFORE UPDATE OR DELETE OR TRUNCATE
          ON audit_events FOR EACH STATEMENT EXECUTE FUNCTION gitv_audit_append_only();
        """
    )
    op.create_table(
        "rate_limits",
        sa.Column("key", sa.String(100), primary_key=True),
        sa.Column("window_start", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("count", sa.Integer, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("rate_limits")
    op.execute("DROP TRIGGER audit_events_append_only ON audit_events")
    op.execute("DROP FUNCTION gitv_audit_append_only()")
    for table in ("audit_events", "occurrences", "findings", "components", "scans", "repositories"):
        op.drop_table(table)
