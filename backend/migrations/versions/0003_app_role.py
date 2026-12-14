"""Restricted role gitv_app for the running application (AP-5.4, SEC-09, 10 section 6)

The application switches to this role after connecting (``GITV_DATABASE_ROLE=gitv_app``).
Migrations keep running as the owner. On ``audit_events`` the role has only SELECT and
INSERT, so even a bug or an injected statement in the application cannot change history;
the trigger from 0002 stays as a second barrier.

If the connecting user may not create roles, the migration only reports a notice: the
application then runs without the role (the startup log warns in production).

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'gitv_app') THEN
            IF NOT EXISTS (
              SELECT 1 FROM pg_roles
              WHERE rolname = current_user AND (rolsuper OR rolcreaterole)
            ) THEN
              RAISE NOTICE 'role gitv_app not created: % may not create roles', current_user;
              RETURN;
            END IF;
            CREATE ROLE gitv_app NOLOGIN;
          END IF;

          IF NOT pg_has_role(current_user, 'gitv_app', 'MEMBER') THEN
            EXECUTE format('GRANT gitv_app TO %I', current_user);
          END IF;

          GRANT USAGE ON SCHEMA public TO gitv_app;
          GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO gitv_app;
          GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO gitv_app;
          REVOKE ALL ON alembic_version FROM gitv_app;
          REVOKE UPDATE, DELETE, TRUNCATE ON audit_events FROM gitv_app;

          -- tables of later migrations (owner creates them) get the same rights
          ALTER DEFAULT PRIVILEGES IN SCHEMA public
            GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO gitv_app;
          ALTER DEFAULT PRIVILEGES IN SCHEMA public
            GRANT USAGE, SELECT ON SEQUENCES TO gitv_app;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'gitv_app') THEN
            ALTER DEFAULT PRIVILEGES IN SCHEMA public
              REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM gitv_app;
            ALTER DEFAULT PRIVILEGES IN SCHEMA public
              REVOKE USAGE, SELECT ON SEQUENCES FROM gitv_app;
            REVOKE ALL ON ALL TABLES IN SCHEMA public FROM gitv_app;
            REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM gitv_app;
            REVOKE ALL ON SCHEMA public FROM gitv_app;
          END IF;
        END
        $$;
        """
    )
