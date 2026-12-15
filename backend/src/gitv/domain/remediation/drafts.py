"""Issue and pull request drafts from fixed templates (FR-RW-06, AP-5.3, SEC-08).

Everything that comes from outside GitV (package names, versions, advisory ids and text,
lockfile paths) is put into code spans or a code block, so GitHub renders it as text: no
mentions, no links, no images. The only links are built by GitV itself from advisory ids that
match a strict pattern.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from gitv.domain.remediation.plan import Plan
from gitv.domain.remediation.workflow import Measure

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,99}$")
_SUMMARY_LIMIT = 500
PATH_SEPARATOR = "\u203a"  # single right-pointing angle quotation mark, as in the web UI

MEASURE_TEXT = {
    Measure.UPDATE_DIRECT: "Update the direct dependency",
    Measure.UPDATE_PARENT: "Update the package that pulls this dependency in",
    Measure.NO_FIX_MONITOR: "No fixed version exists yet: monitor the advisory",
    Measure.MANUAL: "Manual measure",
}

_LEVEL = {
    "critical": "Critical",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
    "unknown": "Unknown",
}


@dataclass(frozen=True, slots=True)
class DraftInput:
    display_id: str
    ids: tuple[str, ...]
    summary: str
    priority: int
    reasons: tuple[Mapping[str, Any], ...]  # as stored: key, delta, params
    plan: Plan


@dataclass(frozen=True, slots=True)
class Draft:
    title: str
    body: str

    def as_json(self) -> dict[str, str]:
        return {"title": self.title, "body": self.body}


def code(value: object) -> str:
    """Inline code span; backticks and line breaks cannot end it early."""
    text = " ".join(str(value).replace("`", "'").split())
    return f"`{text}`"


def plain(value: object, limit: int = 120) -> str:
    """One line of plain text for titles (titles do not render links or mentions)."""
    return " ".join(str(value).split())[:limit]


def _signed(delta: int) -> str:
    return f"+{delta}" if delta > 0 else ("±0" if delta == 0 else str(delta))


def reason_line(reason: Mapping[str, Any]) -> str:
    key = str(reason.get("key"))
    delta = int(reason.get("delta", 0))
    p: Mapping[str, Any] = reason.get("params") or {}
    if key == "severity":
        level = _LEVEL.get(str(p.get("level")), "Unknown")
        score = p.get("score")
        text = f"Severity {level}" + (f" {float(score):.1f}" if score is not None else "")
        if p.get("method"):
            text += (
                f" ({code(p['method'])}"
                + (f" from {code(p['source'])}" if p.get("source") else "")
                + ")"
            )
        return f"{text}: base P{int(p.get('base', 3))}"
    if key == "dependency":
        return f"{'Direct' if p.get('direct') else 'Transitive'} dependency: {_signed(delta)}"
    if key == "scope":
        label = "Development only" if p.get("scope") == "dev" else "Used in production"
        return f"{label}: {_signed(delta)}"
    if key == "fix":
        if p.get("available"):
            return f"Fix available ({code(p.get('version'))}): {_signed(delta)}"
        return f"No fix available: {_signed(delta)}"
    return f"{code(key)}: {_signed(delta)}"


def _id_with_link(advisory_id: str) -> str:
    if _ID.match(advisory_id):
        return f"{code(advisory_id)} ([OSV](https://osv.dev/vulnerability/{advisory_id}))"
    return code(advisory_id)


def _summary_block(summary: str) -> list[str]:
    text = summary.replace("`", "'").strip()
    if not text:
        return []
    if len(text) > _SUMMARY_LIMIT:
        text = text[:_SUMMARY_LIMIT].rstrip() + " …"
    return ["Advisory summary, quoted as plain text:", "", "```text", text, "```", ""]


def _finding_section(item: DraftInput) -> list[str]:
    plan = item.plan
    path = (
        f" {PATH_SEPARATOR} ".join(code(name) for name in plan.path) if plan.path else "not known"
    )
    lines = [
        f"- **Advisory:** {', '.join(_id_with_link(i) for i in item.ids)}",
        f"- **Package:** {code(plan.name)} {code(plan.installed)} in {code(plan.lockfile)}",
        f"- **Path:** {path}",
        f"- **Priority:** P{item.priority}",
        "",
        *[f"- {reason_line(r)}" for r in item.reasons],
        "",
        *_summary_block(item.summary),
    ]
    return lines


def _plan_section(plan: Plan) -> list[str]:
    lines = ["## Plan", "", f"- Measure: {MEASURE_TEXT[plan.measure]} ({code(plan.measure.value)})"]
    if plan.parent:
        lines.append(f"- Parent package: {code(plan.parent)}")
    if plan.candidate:
        major = (
            " (major update: check the changelog for breaking changes)" if plan.major_update else ""
        )
        lines.append(
            f"- Update {code(plan.name)} from {code(plan.installed)}"
            f" to {code(plan.candidate)}{major}"
        )
    if plan.resolved:
        lines.append(f"- Solves: {', '.join(code(i) for i in plan.resolved)}")
    if plan.unresolved:
        lines.append(
            f"- Not solved, no fixed version: {', '.join(code(i) for i in plan.unresolved)}"
        )
    if plan.command:
        lines += ["", "```sh", plan.command.replace("`", "'"), "```"]
    return [*lines, ""]


def _checklist(plan: Plan, ids: Sequence[str]) -> list[str]:
    items = []
    if plan.candidate and plan.measure is Measure.UPDATE_PARENT and plan.parent:
        items.append(
            f"- [ ] Update {code(plan.parent)} so that {code(plan.name)}"
            f" is at least {code(plan.candidate)}"
        )
    elif plan.candidate:
        items.append(f"- [ ] Update {code(plan.name)} to at least {code(plan.candidate)}")
    else:
        items.append("- [ ] Check the advisory again for a fixed version")
    items += [
        "- [ ] All CI checks pass",
        f"- [ ] A new GitV scan no longer reports {', '.join(code(i) for i in ids)}",
    ]
    return ["## Checklist", "", *items, ""]


FOOTER = "Generated by GitV from a fixed template."


def issue_draft(item: DraftInput) -> Draft:
    plan = item.plan
    title = plain(f"{item.display_id} in {plan.name} {plan.installed} (P{item.priority})")
    body = [
        "## Vulnerable dependency",
        "",
        *_finding_section(item),
        *_plan_section(plan),
        *_checklist(plan, [item.display_id]),
        FOOTER,
    ]
    return Draft(title, "\n".join(body) + "\n")


def pull_request_draft(item: DraftInput) -> Draft | None:
    """No pull request without a fixed version (FR-RW-04: no_fix_monitor)."""
    plan = item.plan
    if plan.candidate is None:
        return None
    title = plain(f"Update {plan.name} to {plan.candidate} ({item.display_id})")
    body = [
        "## Why",
        "",
        *_finding_section(item),
        *_plan_section(plan),
        *_checklist(plan, [item.display_id]),
        FOOTER,
    ]
    return Draft(title, "\n".join(body) + "\n")
