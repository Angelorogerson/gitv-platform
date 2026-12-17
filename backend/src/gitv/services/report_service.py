"""Scan and remediation reports as JSON and Markdown (FR-RA-04 to FR-RA-06).

- Same input, same bytes: every list has a fixed order, keys are sorted, times are UTC.
- The JSON follows a published schema (``gitv/reports/*.schema.json``, served under
  ``/api/v1/schemas/``). Foreign text from advisories is not included (SEC-08).
"""

import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from importlib import resources
from typing import Any

PRIORITIES = ("P1", "P2", "P3", "P4")
SCHEMA_VERSION = 1
SCHEMAS = ("scan-report", "remediation-report")


def schema_text(name: str) -> str:
    """The published JSON schema for one report kind."""
    if name not in SCHEMAS:
        raise KeyError(name)
    return resources.files("gitv.reports").joinpath(f"{name}.schema.json").read_text("utf-8")


def utc_text(value: datetime | None) -> str | None:
    """ISO 8601 in UTC with a trailing Z; naive times are taken as UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return utc_text(value)
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def canonical_json(report: Mapping[str, Any]) -> bytes:
    """Byte-stable JSON (FR-RA-06): sorted keys, two-space indent, UTF-8, final newline."""
    text = json.dumps(_plain(report), sort_keys=True, indent=2, ensure_ascii=False)
    return (text + "\n").encode("utf-8")


def _sort_key(value: Any) -> str:
    return json.dumps(_plain(value), sort_keys=True)


def scan_report(
    summary: Mapping[str, Any],
    findings: Sequence[Mapping[str, Any]],
    audit_chain: Mapping[str, Any],
) -> dict[str, Any]:
    repository = summary["repository"]
    rows = [
        {
            "priority": f"P{f['priority']}",
            "advisory": f["advisory"]["display_id"],
            "package": f["package"]["name"],
            "version": f["package"]["version"],
            "severity": f["severity"]["level"],
            "cvss": None if f["severity"]["score"] is None else float(f["severity"]["score"]),
            "fixed_version": f["fixed_version"],
            "direct": f["direct"],
            "scope": f["scope"],
        }
        for f in findings
    ]
    rows.sort(key=lambda r: (r["priority"], r["advisory"], r["package"], r["version"], r["scope"]))
    return {
        "report": "scan",
        "schema_version": SCHEMA_VERSION,
        "audit_chain": dict(audit_chain),
        "repository": f"{repository['owner']}/{repository['name']}",
        "commit_sha": summary["commit_sha"],
        "finished_at": utc_text(summary["finished_at"]),
        "outcome": summary["outcome"],
        "lockfiles": sorted(summary["lockfiles"]),
        "package_count": summary["package_count"],
        "findings_by_priority": {p: summary["findings_by_priority"].get(p, 0) for p in PRIORITIES},
        "notices": sorted((_plain(n) for n in summary["notices"]), key=_sort_key),
        "unsupported": sorted(summary["unsupported"]),
        "gitv_version": summary["gitv_version"],
        "findings": rows,
    }


def _cell(value: Any) -> str:
    text = "-" if value is None or value == "" else str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def _row(values: Sequence[Any]) -> str:
    return "| " + " | ".join(_cell(v) for v in values) + " |"


def _chain_text(chain: Mapping[str, Any]) -> str:
    if chain["intact"]:
        return f"hash chain intact ({chain['events']} events)"
    return f"hash chain BROKEN at event {chain['first_break_id']} ({chain['events']} events)"


def scan_report_markdown(report: Mapping[str, Any]) -> str:
    lines = [
        f"**GitV scan report: {_cell(report['repository'])}**",
        "",
        f"- Commit: `{report['commit_sha']}`",
        f"- Finished: {report['finished_at'] or '-'}",
        f"- Result: {report['outcome']}",
        f"- Lockfiles: {', '.join(report['lockfiles']) or '-'}",
        f"- Packages: {report['package_count']}",
        "- Findings: "
        + ", ".join(f"{p} {report['findings_by_priority'].get(p, 0)}" for p in PRIORITIES),
        f"- GitV version: {report['gitv_version']}",
        f"- Audit trail: {_chain_text(report['audit_chain'])}",
        "",
        "| Priority | Advisory | Package | Version | Severity | CVSS | Fixed in | Direct | Scope |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for f in report["findings"]:
        lines.append(
            _row(
                (
                    f["priority"],
                    f["advisory"],
                    f["package"],
                    f["version"],
                    f["severity"],
                    f["cvss"],
                    f["fixed_version"],
                    "yes" if f["direct"] else "no",
                    f["scope"],
                )
            )
        )
    notices = report["notices"]
    if notices or report["unsupported"]:
        lines += ["", "Notices:", ""]
        lines += [f"- {_cell(n.get('code'))}: {_cell(n.get('detail'))}" for n in notices]
        lines += [f"- not supported: {_cell(p)}" for p in report["unsupported"]]
    return "\n".join(lines) + "\n"


def remediation_report(
    record: Any,
    finding: Mapping[str, Any],
    audit_chain: Mapping[str, Any],
    gitv_version: str,
) -> dict[str, Any]:
    """FR-RA-05: finding, plan, history, pull request, checks, before and after, chain check.

    ``record`` is a ``RemediationRecord``; ``finding`` is the finding detail with history.
    """
    repository = finding["repository"]
    repo = f"{repository['owner']}/{repository['name']}"
    after = record.after_scan_id
    checks = sorted(
        (
            {
                "name": c["name"],
                "status": c["status"],
                "conclusion": c.get("conclusion"),
                "url": c.get("url"),
            }
            for c in record.checks
        ),
        key=lambda c: (c["name"], c["url"] or ""),
    )
    compare = (
        f"/repositories/{repo}?base={record.before_scan_id}&head={after}"
        if after is not None
        else None
    )
    return {
        "report": "remediation",
        "schema_version": SCHEMA_VERSION,
        "gitv_version": gitv_version,
        "audit_chain": dict(audit_chain),
        "finding": {
            "id": finding["id"],
            "repository": repo,
            "ecosystem": finding["ecosystem"],
            "package": finding["package_name"],
            "advisory": finding["advisory"]["display_id"],
            "severity": finding["severity"]["level"],
            "priority": f"P{finding['priority']}",
            "state": finding["state"],
        },
        "plan": {
            "action": record.action,
            "installed_version": record.installed_version,
            "target_version": record.target_version,
            "major_update": record.major_update,
            "lockfile": record.lockfile,
            "base_branch": record.base_branch,
        },
        "pull_request": {
            "branch": record.branch,
            "number": record.pr_number,
            "url": record.pr_url,
            "head_sha": record.head_sha,
            "workflow_run_url": record.workflow_run_url,
        },
        "validation": record.validation,
        "checks": checks,
        "before_after": {
            "before_scan_id": record.before_scan_id,
            "branch_scan_id": record.branch_scan_id,
            "after_scan_id": after,
            "compare": compare,
        },
        "result": {
            "step": record.step,
            "failure_code": record.failure_code,
            "failure_detail": record.failure_detail,
            "failure_url": record.failure_url,
            "started_at": utc_text(record.created_at),
            "finished_at": utc_text(record.finished_at),
        },
        "history": [
            {
                "at": utc_text(h["at"]),
                "actor": h["actor"],
                "type": h["type"],
                "old_value": h["old_value"],
                "new_value": h["new_value"],
                "reason": h["reason"],
                "refs": _plain(h["refs"]),
            }
            for h in finding["history"]
        ],
    }


def remediation_report_markdown(report: Mapping[str, Any]) -> str:
    f = report["finding"]
    plan = report["plan"]
    pr = report["pull_request"]
    result = report["result"]
    ba = report["before_after"]
    major = " (new major version, confirmed)" if plan["major_update"] else ""
    failure = ""
    if result["failure_code"]:
        failure = f" ({result['failure_code']}: {_cell(result['failure_detail'])})"
    lines = [
        f"**GitV remediation report: {_cell(f['package'])} in {_cell(f['repository'])}**",
        "",
        f"- Finding: {f['id']}, {_cell(f['advisory'])}, {f['priority']}, "
        f"severity {_cell(f['severity'])}, state {_cell(f['state'])}",
        f"- Plan: {plan['action']} {_cell(plan['installed_version'])} to "
        f"{_cell(plan['target_version'])}{major}",
        f"- Lockfile: {_cell(plan['lockfile'])} on {_cell(plan['base_branch'])}",
        f"- Branch: `{pr['branch']}`",
        f"- Pull request: {_cell(pr['url'])}",
        f"- Head commit: {_cell(pr['head_sha'])}",
        f"- Validation: {_cell(report['validation'])}",
        f"- Result: {result['step']}{failure}",
        f"- Scans: before {ba['before_scan_id']}, branch {_cell(ba['branch_scan_id'])}, "
        f"after {_cell(ba['after_scan_id'])}",
        f"- Started: {result['started_at']}, finished: {_cell(result['finished_at'])}",
        f"- GitV version: {report['gitv_version']}",
        f"- Audit trail: {_chain_text(report['audit_chain'])}",
        "",
        "Checks:",
        "",
        "| Check | Status | Conclusion | Link |",
        "|---|---|---|---|",
    ]
    lines += [_row((c["name"], c["status"], c["conclusion"], c["url"])) for c in report["checks"]]
    lines += [
        "",
        "History:",
        "",
        "| At | Actor | Event | From | To | Reason |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        _row((h["at"], h["actor"], h["type"], h["old_value"], h["new_value"], h["reason"]))
        for h in report["history"]
    ]
    return "\n".join(lines) + "\n"
