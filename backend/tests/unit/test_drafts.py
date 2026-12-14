"""AP-5.3: issue and pull request drafts (FR-RW-06, AK-09.6, SEC-08).

Snapshots live in ``tests/unit/snapshots``. After a deliberate template change, write them
again with ``GITV_UPDATE_SNAPSHOTS=1 pytest tests/unit/test_drafts.py`` and review the diff.
"""

import os
import re
from pathlib import Path

import pytest

from gitv.domain.dependencies.models import Ecosystem
from gitv.domain.remediation.drafts import DraftInput, issue_draft, pull_request_draft
from gitv.domain.remediation.plan import PlanFinding, PlanInput, make_plan

SNAPSHOTS = Path(__file__).parent / "snapshots"

REASONS = (
    {
        "key": "severity",
        "delta": 0,
        "params": {
            "level": "high",
            "score": 7.5,
            "method": "CVSS_V3",
            "source": "GHSA-hrpp-h998-j3pp",
            "base": 2,
        },
    },
    {"key": "dependency", "delta": -1, "params": {"direct": True}},
    {"key": "scope", "delta": 0, "params": {"scope": "prod"}},
    {"key": "fix", "delta": 0, "params": {"available": True, "version": "6.5.3"}},
)


def draft_input(
    *,
    summary: str = "qs vulnerable to Prototype Pollution",
    name: str = "qs",
    fixed: str | None = "6.5.3",
    direct: bool = True,
    path: tuple[str, ...] = ("qs",),
) -> DraftInput:
    plan = make_plan(
        PlanInput(
            Ecosystem.NPM,
            name,
            "6.5.2",
            "package-lock.json",
            direct,
            path,
            (PlanFinding("GHSA-hrpp-h998-j3pp", fixed),),
        )
    )
    return DraftInput(
        "GHSA-hrpp-h998-j3pp", ("GHSA-hrpp-h998-j3pp", "CVE-2022-24999"), summary, 1, REASONS, plan
    )


def check_snapshot(name: str, text: str) -> None:
    path = SNAPSHOTS / name
    if os.environ.get("GITV_UPDATE_SNAPSHOTS") == "1":
        path.write_text(text, encoding="utf-8", newline="\n")
    assert text == path.read_text(encoding="utf-8")


def test_issue_snapshot() -> None:
    draft = issue_draft(draft_input())
    assert draft.title == "GHSA-hrpp-h998-j3pp in qs 6.5.2 (P1)"
    check_snapshot("issue_update_direct.md", draft.body)


def test_pull_request_snapshot() -> None:
    draft = pull_request_draft(draft_input())
    assert draft is not None
    assert draft.title == "Update qs to 6.5.3 (GHSA-hrpp-h998-j3pp)"
    check_snapshot("pull_request_update_direct.md", draft.body)


def test_transitive_snapshot() -> None:
    item = draft_input(direct=False, path=("express", "body-parser", "qs"))
    check_snapshot("issue_update_parent.md", issue_draft(item).body)


def test_no_fix_gives_no_pull_request() -> None:
    item = draft_input(fixed=None)
    assert pull_request_draft(item) is None
    body = issue_draft(item).body
    assert "Check the advisory again for a fixed version" in body
    assert "no_fix_monitor" in body


def test_draft_contains_ids_links_priority_plan_and_checklist() -> None:
    """AK-09.6."""
    body = issue_draft(draft_input()).body
    assert "[OSV](https://osv.dev/vulnerability/GHSA-hrpp-h998-j3pp)" in body
    assert "[OSV](https://osv.dev/vulnerability/CVE-2022-24999)" in body
    assert "**Priority:** P1" in body
    assert "Direct dependency: -1" in body
    assert "## Plan" in body
    assert "- [ ] All CI checks pass" in body


def outside_code(markdown: str) -> str:
    """The markdown with code blocks and code spans removed: what GitHub would render."""
    without_blocks = re.sub(r"```.*?```", "", markdown, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", without_blocks)


HOSTILE = (
    "Exploit ``` @octocat [click](https://evil.example) ![x](https://evil.example/p.png) "
    "<img src=x onerror=alert(1)> #1 `code`\n## Heading"
)


@pytest.mark.parametrize("field", ["summary", "name"])
def test_text_from_outside_is_never_rendered(field: str) -> None:
    """FR-RW-06: no mention, link, image or HTML from the advisory or the lockfile."""
    item = draft_input(summary=HOSTILE) if field == "summary" else draft_input(name=HOSTILE)
    for draft in (issue_draft(item), pull_request_draft(item)):
        assert draft is not None
        rendered = outside_code(draft.body)
        assert "@octocat" not in rendered
        assert "evil.example" not in rendered
        assert "<img" not in rendered
        assert "## Heading" not in rendered
        assert "\n" not in draft.title


def test_scoped_npm_name_is_not_a_mention() -> None:
    body = issue_draft(draft_input(name="@types/node")).body
    assert "@types" not in outside_code(body)
    assert "`@types/node`" in body


def test_strange_advisory_id_gets_no_link() -> None:
    item = draft_input()
    odd = DraftInput(
        "x](https://evil.example)", ("x](https://evil.example)",), "", 1, REASONS, item.plan
    )
    assert "evil.example" not in outside_code(issue_draft(odd).body)


def test_same_input_same_text() -> None:
    assert issue_draft(draft_input()).body == issue_draft(draft_input()).body
