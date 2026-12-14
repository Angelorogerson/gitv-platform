"""Scan report as JSON and Markdown (FR-RA-04). Foreign text is not included."""

from typing import Any

PRIORITIES = ("P1", "P2", "P3", "P4")


def scan_report(
    summary: dict[str, Any], findings: list[dict[str, Any]], audit_chain: dict[str, Any]
) -> dict[str, Any]:
    repository = summary["repository"]
    return {
        "audit_chain": audit_chain,
        "repository": f"{repository['owner']}/{repository['name']}",
        "commit_sha": summary["commit_sha"],
        "finished_at": summary["finished_at"],
        "outcome": summary["outcome"],
        "lockfiles": summary["lockfiles"],
        "package_count": summary["package_count"],
        "findings_by_priority": summary["findings_by_priority"],
        "notices": summary["notices"],
        "unsupported": summary["unsupported"],
        "gitv_version": summary["gitv_version"],
        "findings": [
            {
                "priority": f"P{f['priority']}",
                "advisory": f["advisory"]["display_id"],
                "package": f["package"]["name"],
                "version": f["package"]["version"],
                "severity": f["severity"]["level"],
                "cvss": f["severity"]["score"],
                "fixed_version": f["fixed_version"],
                "direct": f["direct"],
                "scope": f["scope"],
            }
            for f in findings
        ],
    }


def _cell(value: Any) -> str:
    text = "-" if value is None or value == "" else str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def _chain_text(chain: dict[str, Any]) -> str:
    if chain["intact"]:
        return f"hash chain intact ({chain['events']} events)"
    return f"hash chain BROKEN at event {chain['first_break_id']} ({chain['events']} events)"


def scan_report_markdown(report: dict[str, Any]) -> str:
    finished = report["finished_at"]
    lines = [
        f"**GitV scan report: {_cell(report['repository'])}**",
        "",
        f"- Commit: `{report['commit_sha']}`",
        f"- Finished: {finished.isoformat() if finished else '-'}",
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
            "| "
            + " | ".join(
                _cell(v)
                for v in (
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
            + " |"
        )
    notices = report["notices"]
    if notices or report["unsupported"]:
        lines += ["", "Notices:", ""]
        lines += [f"- {_cell(n['code'])}: {_cell(n['detail'])}" for n in notices]
        lines += [f"- not supported: {_cell(p)}" for p in report["unsupported"]]
    return "\n".join(lines) + "\n"
