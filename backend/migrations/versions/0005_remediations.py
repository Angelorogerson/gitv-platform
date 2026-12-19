"""remediations (AP-6.4, 10 section 3)

One row per attempt to fix a finding through the GitV App. ``step`` is where the attempt
stands (dispatched, branch_pushed, pull_request_open, verified_on_branch, merged, fixed,
failed, closed); ``finished_at`` is set for the last three. At most one unfinished attempt
per finding. ``checks`` keeps name, result and link of every check read (FR-CV-04).

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STEPS = (
    "dispatched",
    "branch_pushed",
    "pull_request_open",
    "verified_on_branch",
    "merged",
    "fixed",
    "failed",
    "closed",
)


def upgrade() -> None:
    op.create_table(
        "remediations",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("finding_id", sa.BigInteger, sa.ForeignKey("findings.id"), nullable=False),
        sa.Column("repository_id", sa.BigInteger, sa.ForeignKey("repositories.id"), nullable=False),
        sa.Column("user_id", sa.BigInteger, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("ecosystem", sa.String(16), nullable=False),
        sa.Column("package", sa.String(255), nullable=False),
        sa.Column("installed_version", sa.String(255), nullable=False),
        sa.Column("target_version", sa.String(255), nullable=False),
        sa.Column("major_update", sa.Boolean, nullable=False),
        sa.Column("lockfile", sa.String(1024), nullable=False),
        sa.Column("base_branch", sa.String(255), nullable=False),
        sa.Column("branch", sa.String(255), nullable=False, unique=True),
        sa.Column("step", sa.String(24), nullable=False),
        sa.Column("validation", sa.String(16)),
        sa.Column("failure_code", sa.String(64)),
        sa.Column("failure_detail", sa.Text),
        sa.Column("failure_url", sa.Text),
        sa.Column("workflow_run_id", sa.BigInteger),
        sa.Column("workflow_run_url", sa.Text),
        sa.Column("pr_title", sa.Text, nullable=False),
        sa.Column("pr_body", sa.Text, nullable=False),
        sa.Column("pr_number", sa.Integer),
        sa.Column("pr_url", sa.Text),
        sa.Column("head_sha", sa.String(64)),
        sa.Column("checks", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("checks_since", sa.DateTime(timezone=True)),
        sa.Column("before_scan_id", sa.BigInteger, sa.ForeignKey("scans.id"), nullable=False),
        sa.Column("branch_scan_id", sa.BigInteger, sa.ForeignKey("scans.id")),
        sa.Column("after_scan_id", sa.BigInteger, sa.ForeignKey("scans.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("refreshed_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "action IN ('update_direct', 'update_parent', 'no_fix_monitor', 'manual')",
            name="ck_remediation_action",
        ),
        sa.CheckConstraint(
            "step IN (" + ", ".join(f"'{s}'" for s in STEPS) + ")", name="ck_remediation_step"
        ),
        sa.CheckConstraint(
            "validation IS NULL OR validation IN ('pending', 'passed', 'failed', 'no_checks')",
            name="ck_remediation_validation",
        ),
    )
    op.create_index("ix_remediations_finding", "remediations", ["finding_id"])
    op.create_index(
        "ux_remediations_active",
        "remediations",
        ["finding_id"],
        unique=True,
        postgresql_where=sa.text("finished_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("remediations")
