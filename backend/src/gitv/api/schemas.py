"""Request and response models; the generated OpenAPI is the binding contract (OP-13)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ScanRequest(BaseModel):
    url: str = Field(max_length=300, examples=["https://github.com/octocat/Hello-World"])


class RepositoryName(BaseModel):
    owner: str
    name: str


class Notice(BaseModel):
    code: str
    detail: str
    lockfile: str | None = None


class ScanSummary(BaseModel):
    id: int
    repository: RepositoryName
    commit_sha: str
    trigger: Literal["manual", "verification"]
    status: Literal["queued", "running", "finished"]
    outcome: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    rate_limit_reset_at: datetime | None
    notices: list[Notice]
    lockfiles: list[str]
    unsupported: list[str]
    package_count: int
    findings_by_priority: dict[str, int]
    gitv_version: str


class Package(BaseModel):
    ecosystem: str
    name: str
    version: str
    purl: str


class AdvisoryRef(BaseModel):
    display_id: str
    ids: list[str]


class SeverityOut(BaseModel):
    level: Literal["critical", "high", "medium", "low", "unknown"]
    score: float | None
    method: str | None
    source: str | None


class Reason(BaseModel):
    key: Literal["severity", "dependency", "scope", "fix"]
    delta: int
    params: dict[str, Any]


class FindingItem(BaseModel):
    id: int
    package: Package
    lockfile: str
    direct: bool
    scope: Literal["prod", "dev"]
    path: list[str]
    other_paths: int
    advisory: AdvisoryRef
    summary: str
    severity: SeverityOut
    fixed_version: str | None
    fix_available: bool
    priority: int = Field(ge=1, le=4)
    reasons: list[Reason]
    state: str


class FindingPage(BaseModel):
    items: list[FindingItem]
    next_cursor: str | None


class ComponentItem(BaseModel):
    ecosystem: str
    name: str
    version: str
    purl: str
    lockfile: str
    direct: bool
    scope: Literal["prod", "dev"]
    optional: bool
    unparsable: bool
    path: list[str]
    other_paths: int


class ComponentPage(BaseModel):
    items: list[ComponentItem]
    next_cursor: str | None


class ScanListItem(BaseModel):
    id: int
    commit_sha: str
    status: str
    outcome: str | None
    created_at: datetime
    finished_at: datetime | None


class RepositoryOverview(BaseModel):
    owner: str
    name: str
    default_branch: str
    latest_completed_scan_id: int | None
    open_findings_by_priority: dict[str, int]
    scans: list[ScanListItem]


class FindingRef(BaseModel):
    ecosystem: str
    package_name: str
    group_key: str
    ids: list[str]


class Rename(BaseModel):
    before: FindingRef
    after: FindingRef


class PackageChangeOut(BaseModel):
    ecosystem: str
    name: str
    old_versions: list[str]
    new_versions: list[str]


class ComparisonOut(BaseModel):
    base: int
    head: int
    fixed: list[FindingRef]
    new: list[FindingRef]
    unchanged: list[FindingRef]
    renamed: list[Rename]
    changed_packages: list[PackageChangeOut]


class PlanOut(BaseModel):
    """Remediation plan for one package version in one lockfile (FR-RW-05)."""

    ecosystem: str
    package: str
    installed: str
    lockfile: str
    candidate: str | None
    major_update: bool
    measure: Literal["update_direct", "update_parent", "no_fix_monitor", "manual"]
    parent: str | None
    resolved: list[str]
    unresolved: list[str]
    path: list[str]
    command: str | None


class DraftOut(BaseModel):
    title: str
    body: str


class DraftsOut(BaseModel):
    """Issue and pull request text from fixed templates (FR-RW-06)."""

    lockfile: str
    issue: DraftOut
    pull_request: DraftOut | None


class OccurrenceOut(BaseModel):
    version: str
    purl: str
    lockfile: str
    direct: bool
    scope: Literal["prod", "dev"]
    path: list[str]
    other_paths: int
    fixed_version: str | None
    fix_available: bool
    priority: int
    reasons: list[Reason]
    plan: PlanOut


class HistoryEntry(BaseModel):
    at: datetime
    actor: str
    type: str
    old_value: str | None
    new_value: str | None
    reason: str | None
    refs: dict[str, Any]


class AdvisoryLink(BaseModel):
    id: str
    url: str


class FindingDetail(BaseModel):
    id: int
    repository: RepositoryName
    ecosystem: str
    package_name: str
    advisory: AdvisoryRef
    links: list[AdvisoryLink]
    summary: str
    severity: SeverityOut
    priority: int
    due_days: int | None
    state: str
    # States a user may choose next (FR-RW-02); the frontend does not compute them (11).
    allowed_targets: list[str]
    first_seen_scan: int
    last_seen_scan: int
    occurrences: list[OccurrenceOut]
    history: list[HistoryEntry]


class Health(BaseModel):
    status: Literal["ok"]
    version: str
