"""Let the migrating owner switch to gitv_app (fix for 0003 on PostgreSQL 16 and later)

Since PostgreSQL 16 a role created by a non-superuser with CREATEROLE gives its creator
an implicit membership with ADMIN OPTION but without SET (``createrole_self_grant`` is
empty by default). 0003 only checked for membership, so on Neon the owner was a member
but ``SET ROLE gitv_app`` failed with "permission denied to set role". This grants the
SET option where it is missing. Superusers and existing SET grants are left alone.

Revision ID: 0006
Revises: 0005
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'gitv_app')
             AND NOT pg_has_role(current_user, 'gitv_app', 'SET') THEN
            EXECUTE format('GRANT gitv_app TO %I WITH INHERIT FALSE, SET TRUE', current_user);
          END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    """Nothing to undo: removing the SET option would break the running application."""
