"""AP-5.2: update candidate and plan (FR-RW-03 to FR-RW-05, AK-09.1 to AK-09.5)."""

import pytest

from gitv.domain.dependencies.models import Ecosystem
from gitv.domain.remediation.plan import (
    PlanFinding,
    PlanInput,
    is_major_update,
    make_plan,
    update_candidate,
)
from gitv.domain.remediation.workflow import Measure

NPM, PYPI = Ecosystem.NPM, Ecosystem.PYPI


def item(
    findings: tuple[PlanFinding, ...],
    *,
    name: str = "lodash",
    installed: str = "4.17.15",
    lockfile: str = "package-lock.json",
    direct: bool = True,
    path: tuple[str, ...] = ("lodash",),
    ecosystem: Ecosystem = NPM,
) -> PlanInput:
    return PlanInput(ecosystem, name, installed, lockfile, direct, path, findings)


def test_candidate_fixes_all_findings_of_the_package() -> None:
    """AK-09.1: several findings with a fix give the smallest version that fixes all."""
    plan = make_plan(
        item(
            (
                PlanFinding("GHSA-p6mc-m468-83gw", "4.17.19"),
                PlanFinding("GHSA-35jh-r3h4-6jhm", "4.17.21"),
                PlanFinding("GHSA-29mw-wpgm-hmr9", "4.17.20"),
            )
        )
    )
    assert plan.candidate == "4.17.21"
    assert plan.major_update is False
    assert plan.measure is Measure.UPDATE_DIRECT
    assert plan.resolved == ("GHSA-p6mc-m468-83gw", "GHSA-35jh-r3h4-6jhm", "GHSA-29mw-wpgm-hmr9")
    assert plan.unresolved == ()
    assert plan.command == "npm install lodash@4.17.21"


def test_candidate_compares_versions_not_strings() -> None:
    assert update_candidate(NPM, ["1.10.0", "1.9.0"]) == "1.10.0"
    assert update_candidate(PYPI, ["2.0", "2.0.post1", "10.0rc1"]) == "10.0rc1"
    assert update_candidate(NPM, ["1.2.3-beta.1", "1.2.3"]) == "1.2.3"
    assert update_candidate(NPM, ["not-a-version"]) is None
    assert update_candidate(NPM, []) is None


@pytest.mark.parametrize(
    ("ecosystem", "installed", "candidate", "major"),
    [
        (NPM, "1.2.5", "1.2.6", False),
        (NPM, "3.0.2", "4.0.0", True),
        (NPM, "0.4.0", "0.7.0", False),  # FR-RW-03 names the major version only
        (PYPI, "2.31.0", "2.32.0", False),
        (PYPI, "1.26.18", "2.0.7", True),
        (NPM, "unparsable", "2.0.0", False),
    ],
)
def test_major_update(ecosystem: Ecosystem, installed: str, candidate: str, major: bool) -> None:
    """AK-09.2."""
    assert is_major_update(ecosystem, installed, candidate) is major


def test_major_update_is_marked_in_the_plan() -> None:
    plan = make_plan(
        item(
            (PlanFinding("GHSA-xxxx", "4.0.0"),), name="braces", installed="3.0.2", path=("braces",)
        )
    )
    assert plan.major_update is True
    assert plan.as_json()["major_update"] is True


def test_finding_without_fix_is_named_but_not_solved() -> None:
    """AK-09.3: no fix at all gives no_fix_monitor and no command."""
    plan = make_plan(item((PlanFinding("GHSA-none", None),)))
    assert plan.candidate is None
    assert plan.measure is Measure.NO_FIX_MONITOR
    assert plan.resolved == ()
    assert plan.unresolved == ("GHSA-none",)
    assert plan.command is None


def test_mixed_findings_list_the_unsolved_one() -> None:
    """FR-RW-03: findings without a fix are named in the plan, the others are solved."""
    plan = make_plan(item((PlanFinding("GHSA-a", "4.17.21"), PlanFinding("GHSA-none", None))))
    assert plan.candidate == "4.17.21"
    assert plan.measure is Measure.UPDATE_DIRECT
    assert plan.resolved == ("GHSA-a",)
    assert plan.unresolved == ("GHSA-none",)


def test_transitive_dependency_names_the_parent() -> None:
    """AK-09.4: update_parent with the parent package from the path, text only."""
    plan = make_plan(
        item(
            (PlanFinding("GHSA-hrpp-h998-j3pp", "6.5.3"),),
            name="qs",
            installed="6.5.2",
            direct=False,
            path=("express", "body-parser", "qs"),
        )
    )
    assert plan.measure is Measure.UPDATE_PARENT
    assert plan.parent == "body-parser"
    assert plan.command == "npm ls qs"


def test_transitive_dependency_without_known_path() -> None:
    plan = make_plan(item((PlanFinding("GHSA-a", "1.0.1"),), direct=False, path=()))
    assert plan.measure is Measure.UPDATE_PARENT
    assert plan.parent is None


@pytest.mark.parametrize(
    ("lockfile", "command"),
    [
        ("uv.lock", "uv lock --upgrade-package urllib3==2.2.2"),
        ("requirements.txt", "pip install urllib3==2.2.2"),
        ("services/api/uv.lock", "uv lock --upgrade-package urllib3==2.2.2"),
    ],
)
def test_python_commands(lockfile: str, command: str) -> None:
    plan = make_plan(
        item(
            (PlanFinding("GHSA-34jh-p97f-mpxf", "2.2.2"),),
            ecosystem=PYPI,
            name="urllib3",
            installed="2.0.6",
            lockfile=lockfile,
            path=("urllib3",),
        )
    )
    assert plan.command == command


def test_plan_contains_every_part_of_fr_rw_05() -> None:
    """AK-09.5: package, installed version, candidate, solved and unsolved findings, measure,
    major update hint, path and command."""
    plan = make_plan(item((PlanFinding("GHSA-a", "4.17.21"),)))
    assert set(plan.as_json()) == {
        "ecosystem",
        "package",
        "installed",
        "lockfile",
        "candidate",
        "major_update",
        "measure",
        "parent",
        "resolved",
        "unresolved",
        "path",
        "command",
    }
