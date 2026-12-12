"""FR-VI-08 (identity) and FR-CV-06 (scan comparison)."""

from gitv.domain.advisories.models import advisory_from_osv
from gitv.domain.dependencies.models import Ecosystem, Occurrence, Scope
from gitv.domain.dependencies.normalize import make_component
from gitv.domain.findings.compare import FindingSnapshot, compare_scans
from gitv.domain.findings.detect import FindingKey, detect_findings

LODASH_ADVISORY = advisory_from_osv(
    {
        "id": "GHSA-35jh-r3h4-6jhm",
        "aliases": ["CVE-2021-23337"],
        "summary": "Command Injection in lodash",
        "severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:H/UI:N/S:U/C:H/I:H/A:H"}],
        "affected": [
            {
                "package": {"ecosystem": "npm", "name": "lodash"},
                "ranges": [
                    {"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "4.17.21"}]}
                ],
            }
        ],
    }
)


def occ(version: str, lockfile: str, direct: bool, scope: Scope) -> Occurrence:
    return Occurrence(
        make_component(Ecosystem.NPM, "lodash", version), lockfile, direct, scope, path=("lodash",)
    )


def test_fr_vi_08_one_finding_for_several_lockfiles_and_versions() -> None:
    occurrences = [
        occ("4.17.20", "a/package-lock.json", True, Scope.PROD),
        occ("4.17.20", "b/package-lock.json", False, Scope.DEV),
        occ("4.17.19", "c/package-lock.json", False, Scope.PROD),
    ]
    ids = {o.component.purl: ["GHSA-35jh-r3h4-6jhm"] for o in occurrences}
    findings = detect_findings(occurrences, ids, {LODASH_ADVISORY.id: LODASH_ADVISORY})
    assert len(findings) == 1
    finding = findings[0]
    assert finding.key == FindingKey("npm", "lodash", "CVE-2021-23337")
    assert [o.priority.value for o in finding.occurrences] == [1, 3, 2]
    assert finding.priority == 1
    assert finding.summary == "Command Injection in lodash"


def test_no_advisories_no_findings() -> None:
    occurrences = [occ("4.17.21", "package-lock.json", True, Scope.PROD)]
    assert detect_findings(occurrences, {}, {}) == []


def snap(package: str, group: str, *ids: str) -> FindingSnapshot:
    return FindingSnapshot(FindingKey("npm", package, group), frozenset(ids or (group,)))


def test_fr_cv_06_fixed_new_unchanged() -> None:
    before = [snap("lodash", "CVE-1"), snap("qs", "CVE-2")]
    after = [snap("qs", "CVE-2"), snap("express", "CVE-3")]
    result = compare_scans(before, after)
    assert [f.key.group_key for f in result.fixed] == ["CVE-1"]
    assert [f.key.group_key for f in result.new] == ["CVE-3"]
    assert [f.key.group_key for f in result.unchanged] == ["CVE-2"]


def test_fr_vi_08_renamed_when_ids_overlap() -> None:
    before = [snap("lodash", "GHSA-a", "GHSA-a")]
    after = [snap("lodash", "CVE-9", "CVE-9", "GHSA-a")]
    result = compare_scans(before, after)
    assert result.fixed == [] and result.new == []
    assert [(o.key.group_key, n.key.group_key) for o, n in result.renamed] == [("GHSA-a", "CVE-9")]


def test_fr_vi_08_finding_survives_update_that_does_not_fix_it() -> None:
    before = [snap("qs", "CVE-2")]
    after = [snap("qs", "CVE-2")]
    result = compare_scans(before, after, [("npm", "qs", "6.7.0")], [("npm", "qs", "6.7.1")])
    assert [f.key.group_key for f in result.unchanged] == ["CVE-2"]
    change = result.changed_packages[0]
    assert (change.name, change.old_versions, change.new_versions) == ("qs", ("6.7.0",), ("6.7.1",))


def test_fr_cv_06_added_and_removed_packages() -> None:
    result = compare_scans([], [], [("npm", "a", "1.0.0")], [("npm", "b", "2.0.0")])
    assert [(c.name, c.old_versions, c.new_versions) for c in result.changed_packages] == [
        ("a", ("1.0.0",), ()),
        ("b", (), ("2.0.0",)),
    ]
