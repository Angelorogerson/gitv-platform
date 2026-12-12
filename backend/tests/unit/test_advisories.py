"""FR-VI-03 to FR-VI-06."""

import itertools
import json
from pathlib import Path
from typing import Any

import pytest

from gitv.domain.advisories.fixed import fixed_version, semver_key
from gitv.domain.advisories.group import display_id, group_advisories
from gitv.domain.advisories.models import Advisory, SeverityLevel, advisory_from_osv
from gitv.domain.advisories.severity import assess, level_for_score
from gitv.domain.dependencies.models import Ecosystem

VULNS = Path(__file__).parents[1] / "fixtures" / "osv" / "vulns"
V4 = "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"  # 9.3
V31 = "CVSS:3.1/AV:N/AC:L/PR:H/UI:N/S:U/C:H/I:H/A:H"  # 7.2


def adv(
    id_: str,
    aliases: tuple[str, ...] = (),
    severity: list[dict[str, str]] | None = None,
    db: str | None = None,
    withdrawn: str | None = None,
    affected: list[dict[str, Any]] | None = None,
) -> Advisory:
    data: dict[str, Any] = {"id": id_, "aliases": list(aliases), "modified": "2026-01-01T00:00:00Z"}
    if severity:
        data["severity"] = severity
    if db:
        data["database_specific"] = {"severity": db}
    if withdrawn:
        data["withdrawn"] = withdrawn
    if affected:
        data["affected"] = affected
    return advisory_from_osv(data)


def recorded(osv_id: str) -> Advisory:
    return advisory_from_osv(json.loads((VULNS / f"{osv_id}.json").read_text(encoding="utf-8")))


@pytest.mark.parametrize(
    ("score", "level"),
    [
        (10.0, SeverityLevel.CRITICAL),
        (9.0, SeverityLevel.CRITICAL),
        (8.9, SeverityLevel.HIGH),
        (7.0, SeverityLevel.HIGH),
        (6.9, SeverityLevel.MEDIUM),
        (4.0, SeverityLevel.MEDIUM),
        (3.9, SeverityLevel.LOW),
        (0.1, SeverityLevel.LOW),
        (0.0, SeverityLevel.UNKNOWN),
    ],
)
def test_fr_vi_05_score_boundaries(score: float, level: SeverityLevel) -> None:
    assert level_for_score(score) is level


def test_fr_vi_05_cvss_v4_before_v3() -> None:
    severity = assess(
        adv("A", severity=[{"type": "CVSS_V3", "score": V31}, {"type": "CVSS_V4", "score": V4}])
    )
    assert (severity.level, severity.score, severity.method) == (
        SeverityLevel.CRITICAL,
        9.3,
        "CVSS 4.0",
    )


def test_fr_vi_05_cvss_v31_only() -> None:
    severity = assess(adv("A", severity=[{"type": "CVSS_V3", "score": V31}]))
    assert (severity.level, severity.score, severity.method) == (
        SeverityLevel.HIGH,
        7.2,
        "CVSS 3.1",
    )


def test_fr_vi_05_source_rating_moderate_is_medium() -> None:
    severity = assess(adv("A", db="MODERATE"))
    assert (severity.level, severity.score, severity.method) == (
        SeverityLevel.MEDIUM,
        None,
        "source",
    )


def test_fr_vi_05_nothing_is_unknown() -> None:
    assert assess(adv("A")).level is SeverityLevel.UNKNOWN


def test_fr_vi_05_invalid_vector_falls_back_to_source() -> None:
    severity = assess(adv("A", severity=[{"type": "CVSS_V3", "score": "CVSS:3.1/x"}], db="LOW"))
    assert severity.level is SeverityLevel.LOW


def test_fr_vi_05_group_takes_highest_with_origin() -> None:
    group = group_advisories(
        [
            adv("GHSA-1", aliases=("CVE-1",), db="MODERATE"),
            adv("PYSEC-1", aliases=("CVE-1",), severity=[{"type": "CVSS_V4", "score": V4}]),
        ]
    )[0]
    assert group.severity.level is SeverityLevel.CRITICAL
    assert group.severity.advisory_id == "PYSEC-1"
    assert group.severity.describe() == "Critical (CVSS 4.0 9.3, source PYSEC-1)"


def test_fr_vi_05_recorded_lodash_advisory() -> None:
    severity = assess(recorded("GHSA-35jh-r3h4-6jhm"))
    assert severity.method.startswith("CVSS 3")
    assert severity.level is SeverityLevel.HIGH


def test_fr_vi_03_alias_chain_becomes_one_group_in_any_order() -> None:
    items = [
        adv("GHSA-a", aliases=("CVE-1",)),
        adv("PYSEC-b", aliases=("CVE-1", "GHSA-c")),
        adv("GHSA-c"),
        adv("GHSA-z"),
    ]
    expected = {("CVE-1", ("CVE-1", "GHSA-a", "GHSA-c", "PYSEC-b")), ("GHSA-z", ("GHSA-z",))}
    for order in itertools.permutations(items):
        assert {(g.display_id, g.ids) for g in group_advisories(order)} == expected


def test_fr_vi_03_withdrawn_is_dropped() -> None:
    groups = group_advisories([adv("GHSA-a", withdrawn="2026-01-01T00:00:00Z"), adv("GHSA-b")])
    assert [g.display_id for g in groups] == ["GHSA-b"]


@pytest.mark.parametrize(
    ("ids", "expected"),
    [
        (["PYSEC-2024-1", "GHSA-x", "CVE-2024-2", "CVE-2024-1"], "CVE-2024-1"),
        (["PYSEC-2024-1", "GHSA-y", "GHSA-x"], "GHSA-x"),
        (["PYSEC-2024-2", "OSV-1"], "OSV-1"),
    ],
)
def test_fr_vi_04_display_id(ids: list[str], expected: str) -> None:
    assert display_id(ids) == expected


def _affected(
    name: str, *fixed: str, ecosystem: str = "npm", kind: str = "SEMVER"
) -> dict[str, Any]:
    events: list[dict[str, str]] = [{"introduced": "0"}] + [{"fixed": f} for f in fixed]
    return {
        "package": {"ecosystem": ecosystem, "name": name},
        "ranges": [{"type": kind, "events": events}],
    }


def test_fr_vi_06_smallest_fixed_above_installed_over_several_ranges() -> None:
    advisory = adv("A", affected=[_affected("qs", "6.2.4", "6.7.3", "6.10.3")])
    assert fixed_version([advisory], Ecosystem.NPM, "qs", "6.7.0") == "6.7.3"


def test_fr_vi_06_no_fix() -> None:
    advisory = adv("A", affected=[_affected("x")])
    assert fixed_version([advisory], Ecosystem.NPM, "x", "1.0.0") is None


def test_fr_vi_06_prerelease_ordering() -> None:
    advisory = adv("A", affected=[_affected("x", "2.0.0", "2.0.0-rc.1")])
    assert fixed_version([advisory], Ecosystem.NPM, "x", "1.9.0") == "2.0.0-rc.1"
    assert fixed_version([advisory], Ecosystem.NPM, "x", "2.0.0-rc.1") == "2.0.0"


def test_fr_vi_06_other_package_and_git_ranges_ignored() -> None:
    advisory = adv(
        "A",
        affected=[
            _affected("other", "1.0.1"),
            _affected("x", "abc123", kind="GIT"),
            _affected("x", "1.0.2"),
        ],
    )
    assert fixed_version([advisory], Ecosystem.NPM, "x", "1.0.0") == "1.0.2"


def test_fr_vi_06_pypi_pep440_and_normalized_name() -> None:
    advisory = adv(
        "A",
        affected=[_affected("Url_Lib3", "1.26.19", "2.2.2", ecosystem="PyPI", kind="ECOSYSTEM")],
    )
    assert fixed_version([advisory], Ecosystem.PYPI, "url-lib3", "1.26.18") == "1.26.19"


def test_fr_vi_06_recorded_lodash() -> None:
    assert fixed_version([recorded("GHSA-35jh-r3h4-6jhm")], Ecosystem.NPM, "lodash", "4.17.20") == (
        "4.17.21"
    )


def test_semver_key_precedence() -> None:
    order = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta.2", "1.0.0-beta.11"]
    order += ["1.0.0-rc.1", "1.0.0", "1.0.1"]
    keys = [semver_key(v) for v in order]
    assert keys == sorted(keys)  # type: ignore[type-var]
    assert semver_key("1.0") is None


def test_advisory_from_osv_tolerates_missing_fields() -> None:
    advisory = advisory_from_osv({"id": "X"})
    assert (advisory.aliases, advisory.affected, advisory.withdrawn) == ((), (), None)
