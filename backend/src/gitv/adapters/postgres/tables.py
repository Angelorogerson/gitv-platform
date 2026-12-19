"""Table definitions (SQLAlchemy Core). Migrations in backend/migrations are the source."""

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
)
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

repositories = Table(
    "repositories",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("owner", String(100), nullable=False),
    Column("name", String(100), nullable=False),
    Column("default_branch", String(255), nullable=False),
    Column("installation_id", BigInteger),
    Column("created_at", DateTime(timezone=True)),
)

scans = Table(
    "scans",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("repository_id", BigInteger, ForeignKey("repositories.id"), nullable=False),
    Column("commit_sha", String(40), nullable=False),
    Column("trigger", String(20), nullable=False),
    Column("status", String(20), nullable=False),
    Column("outcome", String(40)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("started_at", DateTime(timezone=True)),
    Column("finished_at", DateTime(timezone=True)),
    Column("notices", JSONB, nullable=False),
    Column("lockfiles", JSONB, nullable=False),
    Column("unsupported", JSONB, nullable=False),
    Column("reset_at", DateTime(timezone=True)),
    Column("attempts", Integer, nullable=False),
    Column("gitv_version", String(20), nullable=False),
)

components = Table(
    "components",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("scan_id", BigInteger, ForeignKey("scans.id"), nullable=False),
    Column("ecosystem", String(10), nullable=False),
    Column("name", String(214), nullable=False),
    Column("version", String(255), nullable=False),
    Column("purl", Text, nullable=False),
    Column("lockfile_path", Text, nullable=False),
    Column("is_direct", Boolean, nullable=False),
    Column("scope", String(4), nullable=False),
    Column("optional", Boolean, nullable=False),
    Column("unparsable", Boolean, nullable=False),
    Column("path", JSONB, nullable=False),
    Column("other_paths_count", Integer, nullable=False),
)

findings = Table(
    "findings",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("repository_id", BigInteger, ForeignKey("repositories.id"), nullable=False),
    Column("ecosystem", String(10), nullable=False),
    Column("package_name", String(214), nullable=False),
    Column("group_key", String(100), nullable=False),
    Column("aliases", JSONB, nullable=False),
    Column("summary", Text, nullable=False),
    Column("state", String(30), nullable=False),
    Column("severity", String(10), nullable=False),
    Column("severity_source", JSONB, nullable=False),
    Column("cvss_score", Numeric(3, 1)),
    Column("priority", SmallInteger, nullable=False),
    Column("first_seen_scan", BigInteger, ForeignKey("scans.id"), nullable=False),
    Column("last_seen_scan", BigInteger, ForeignKey("scans.id"), nullable=False),
)

occurrences = Table(
    "occurrences",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("finding_id", BigInteger, ForeignKey("findings.id"), nullable=False),
    Column("scan_id", BigInteger, ForeignKey("scans.id"), nullable=False),
    Column("component_id", BigInteger, ForeignKey("components.id"), nullable=False),
    Column("fixed_version", String(255)),
    Column("fix_available", Boolean, nullable=False),
    Column("priority", SmallInteger, nullable=False),
    Column("reasons", JSONB, nullable=False),
)

audit_events = Table(
    "audit_events",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("repository_id", BigInteger, ForeignKey("repositories.id")),
    Column("finding_id", BigInteger, ForeignKey("findings.id")),
    Column("at", DateTime(timezone=True), nullable=False),
    Column("actor", String(100), nullable=False),
    Column("type", String(40), nullable=False),
    Column("old_value", Text),
    Column("new_value", Text),
    Column("reason", Text),
    Column("refs", JSONB, nullable=False),
    Column("prev_hash", String(64)),
    Column("hash", String(64), nullable=False),
)

users = Table(
    "users",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("github_id", BigInteger, nullable=False, unique=True),
    Column("login", String(100), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

sessions = Table(
    "sessions",
    metadata,
    Column("id_hash", String(64), primary_key=True),
    Column("user_id", BigInteger, ForeignKey("users.id"), nullable=False),
    Column("csrf_token", String(64), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
)

risk_decisions = Table(
    "risk_decisions",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("finding_id", BigInteger, ForeignKey("findings.id"), nullable=False),
    Column("kind", String(20), nullable=False),
    Column("reason", Text, nullable=False),
    Column("expires_on", Date),
    Column("user_id", BigInteger, ForeignKey("users.id"), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

remediations = Table(
    "remediations",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("finding_id", BigInteger, ForeignKey("findings.id"), nullable=False),
    Column("repository_id", BigInteger, ForeignKey("repositories.id"), nullable=False),
    Column("user_id", BigInteger, ForeignKey("users.id"), nullable=False),
    Column("action", String(20), nullable=False),
    Column("ecosystem", String(16), nullable=False),
    Column("package", String(255), nullable=False),
    Column("installed_version", String(255), nullable=False),
    Column("target_version", String(255), nullable=False),
    Column("major_update", Boolean, nullable=False),
    Column("lockfile", String(1024), nullable=False),
    Column("base_branch", String(255), nullable=False),
    Column("branch", String(255), nullable=False, unique=True),
    Column("step", String(24), nullable=False),
    Column("validation", String(16)),
    Column("failure_code", String(64)),
    Column("failure_detail", Text),
    Column("failure_url", Text),
    Column("workflow_run_id", BigInteger),
    Column("workflow_run_url", Text),
    Column("pr_title", Text, nullable=False),
    Column("pr_body", Text, nullable=False),
    Column("pr_number", Integer),
    Column("pr_url", Text),
    Column("head_sha", String(64)),
    Column("checks", JSONB, nullable=False),
    Column("checks_since", DateTime(timezone=True)),
    Column("before_scan_id", BigInteger, ForeignKey("scans.id"), nullable=False),
    Column("branch_scan_id", BigInteger, ForeignKey("scans.id")),
    Column("after_scan_id", BigInteger, ForeignKey("scans.id")),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("refreshed_at", DateTime(timezone=True)),
    Column("finished_at", DateTime(timezone=True)),
)

rate_limits = Table(
    "rate_limits",
    metadata,
    Column("key", String(100), primary_key=True),
    Column("window_start", DateTime(timezone=True), primary_key=True),
    Column("count", Integer, nullable=False),
)
