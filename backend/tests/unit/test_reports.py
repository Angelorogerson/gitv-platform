"""FR-RA-04 to FR-RA-06: reports are byte-stable and follow their published schemas."""

import json
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import jsonschema_rs
import pytest
from hypothesis import given
from hypothesis import strategies as st

from gitv.services.report_service import (
    SCHEMAS,
    canonical_json,
    remediation_report,
    remediation_report_markdown,
    scan_report,
    scan_report_markdown,
    schema_text,
    utc_text,
)

CHAIN = {"intact": True, "events": 3, "first_break_id": None}


def _finding(
    priority: int, advisory: str, package: str, score: float | None = 7.5
) -> dict[str, Any]:
    return {
        "priority": priority,
        "advisory": {"display_id": advisory},
        "package": {"name": package, "version": "1.0.0"},
        "severity": {"level": "high", "score": None if score is None else Decimal(str(score))},
        "fixed_version": "1.0.1",
        "direct": True,
        "scope": "prod",
    }


FINDINGS = [
    _finding(1, "CVE-2021-1", "lodash"),
    _finding(2, "GHSA-aaaa-bbbb-cccc", "qs", None),
    _finding(2, "CVE-2020-9", "minimist"),
    _finding(4, "PYSEC-2024-1", "black", 2.0),
]


def _summary(**changes: Any) -> dict[str, Any]:
    summary = {
        "repository": {"owner": "demo", "name": "npm"},
        "commit_sha": "a" * 40,
        "finished_at": datetime(2026, 12, 17, 10, 0, tzinfo=UTC),
        "outcome": "completed",
        "lockfiles": ["package-lock.json", "app/package-lock.json"],
        "package_count": 52,
        "findings_by_priority": {"P1": 1, "P2": 2, "P4": 1},
        "notices": [
            {"code": "b_notice", "detail": "second"},
            {"code": "a_notice", "detail": "first", "lockfile": "x"},
        ],
        "unsupported": ["yarn.lock", "Pipfile.lock"],
        "gitv_version": "0.9.0",
    }
    return summary | changes


def _validate(name: str, report: dict[str, Any]) -> None:
    jsonschema_rs.validate(json.loads(schema_text(name)), json.loads(canonical_json(report)))


def test_fr_ra_06_scan_report_matches_schema() -> None:
    _validate("scan-report", scan_report(_summary(), FINDINGS, CHAIN))


@given(st.permutations(FINDINGS), st.permutations(_summary()["notices"]))
def test_fr_ra_06_same_input_in_any_order_gives_same_bytes(
    findings: list[dict[str, Any]], notices: list[dict[str, Any]]
) -> None:
    expected = canonical_json(scan_report(_summary(), FINDINGS, CHAIN))
    report = scan_report(_summary(notices=notices), findings, CHAIN)
    assert canonical_json(report) == expected
    assert scan_report_markdown(report) == scan_report_markdown(
        scan_report(_summary(), FINDINGS, CHAIN)
    )


def test_fr_ra_06_times_are_utc_whatever_the_zone() -> None:
    berlin = timezone(timedelta(hours=1))
    local = _summary(finished_at=datetime(2026, 12, 17, 11, 0, tzinfo=berlin))
    assert canonical_json(scan_report(local, FINDINGS, CHAIN)) == canonical_json(
        scan_report(_summary(), FINDINGS, CHAIN)
    )
    assert utc_text(datetime(2026, 1, 1, 12, 0)) == "2026-01-01T12:00:00Z"
    assert utc_text(None) is None


def test_findings_are_sorted_by_priority_then_advisory() -> None:
    report = scan_report(_summary(), list(reversed(FINDINGS)), CHAIN)
    assert [f["advisory"] for f in report["findings"]] == [
        "CVE-2021-1",
        "CVE-2020-9",
        "GHSA-aaaa-bbbb-cccc",
        "PYSEC-2024-1",
    ]
    assert report["findings_by_priority"] == {"P1": 1, "P2": 2, "P3": 0, "P4": 1}
    assert report["lockfiles"] == ["app/package-lock.json", "package-lock.json"]


def test_json_is_utf8_with_final_newline() -> None:
    data = canonical_json({"b": "ä", "a": Decimal("1.5")})
    assert data == '{\n  "a": 1.5,\n  "b": "ä"\n}\n'.encode()


def test_markdown_cells_cannot_break_the_table() -> None:
    finding = _finding(1, "CVE-1", "evil|pkg\nnext")
    text = scan_report_markdown(scan_report(_summary(), [finding], CHAIN))
    assert "evil\\|pkg next" in text


def _record(**changes: Any) -> SimpleNamespace:
    values: dict[str, Any] = {
        "action": "update_direct",
        "installed_version": "4.17.20",
        "target_version": "4.18.0",
        "major_update": False,
        "lockfile": "package-lock.json",
        "base_branch": "main",
        "branch": "gitv/fix-7-abcdef",
        "pr_number": 101,
        "pr_url": "https://github.invalid/demo/npm/pull/101",
        "head_sha": "b" * 40,
        "workflow_run_url": None,
        "validation": "passed",
        "checks": [
            {"name": "test", "status": "completed", "conclusion": "success", "url": None},
            {"name": "lint", "status": "completed", "conclusion": "success", "url": None},
        ],
        "before_scan_id": 1,
        "branch_scan_id": 2,
        "after_scan_id": 3,
        "step": "fixed",
        "failure_code": None,
        "failure_detail": None,
        "failure_url": None,
        "created_at": datetime(2026, 12, 17, 9, 0, tzinfo=UTC),
        "finished_at": datetime(2026, 12, 17, 9, 30, tzinfo=UTC),
    }
    return SimpleNamespace(**(values | changes))


FINDING = {
    "id": 7,
    "repository": {"owner": "demo", "name": "npm"},
    "ecosystem": "npm",
    "package_name": "lodash",
    "advisory": {"display_id": "CVE-2021-23337"},
    "severity": {"level": "high"},
    "priority": 1,
    "state": "fixed",
    "history": [
        {
            "at": datetime(2026, 12, 17, 9, 0, tzinfo=UTC),
            "actor": "alice",
            "type": "state_changed",
            "old_value": "open",
            "new_value": "remediation_planned",
            "reason": None,
            "refs": {"event": "plan"},
        }
    ],
}


def test_fr_ra_05_remediation_report_matches_schema_and_is_stable() -> None:
    report = remediation_report(_record(), FINDING, CHAIN, "0.9.0")
    _validate("remediation-report", report)
    reordered = _record(checks=list(reversed(_record().checks)))
    again = remediation_report(reordered, FINDING, CHAIN, "0.9.0")
    assert canonical_json(report) == canonical_json(again)
    assert [c["name"] for c in report["checks"]] == ["lint", "test"]
    assert report["before_after"]["compare"] == "/repositories/demo/npm?base=1&head=3"


def test_fr_ra_05_failed_attempt_shows_reason() -> None:
    record = _record(
        step="failed",
        after_scan_id=None,
        failure_code="checks_failed",
        failure_detail="test failed",
        failure_url="https://github.invalid/run/1",
    )
    report = remediation_report(record, FINDING, CHAIN, "0.9.0")
    _validate("remediation-report", report)
    assert report["before_after"]["compare"] is None
    assert "- Result: failed (checks_failed: test failed)" in remediation_report_markdown(report)


@pytest.mark.parametrize("name", SCHEMAS)
def test_schemas_are_valid_json_schema(name: str) -> None:
    schema = json.loads(schema_text(name))
    assert schema["$schema"].endswith("2020-12/schema")
    jsonschema_rs.validator_for(schema)


def test_unknown_schema_name_is_refused() -> None:
    with pytest.raises(KeyError):
        schema_text("../pyproject")
