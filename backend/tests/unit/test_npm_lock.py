"""FR-DI-05 to FR-DI-08 (package-lock.json)."""

import json
from pathlib import Path
from typing import Any

import pytest

from gitv.domain.dependencies.models import Occurrence, Scope
from gitv.domain.dependencies.npm_lock import parse_package_lock

LOCKFILES = Path(__file__).parents[1] / "fixtures" / "lockfiles"


def _lock(packages: dict[str, Any], version: int = 3) -> str:
    return json.dumps({"name": "p", "lockfileVersion": version, "packages": packages})


def _by_name(occurrences: list[Occurrence]) -> dict[str, Occurrence]:
    return {o.component.name: o for o in occurrences}


@pytest.fixture(scope="module")
def demo() -> dict[str, Occurrence]:
    text = (LOCKFILES / "demo-npm" / "package-lock.json").read_text(encoding="utf-8")
    return _by_name(parse_package_lock(text, "package-lock.json").occurrences)


def test_fr_di_05_demo_count_equals_npm_ls_all() -> None:
    text = (LOCKFILES / "demo-npm" / "package-lock.json").read_text(encoding="utf-8")
    occurrences = parse_package_lock(text, "package-lock.json").occurrences
    assert len(occurrences) == 52  # npm ls --all --parseable, measured 12.12.2026
    assert len({o.component.purl for o in occurrences}) == 52


def test_fr_di_06_demo_direct_packages(demo: dict[str, Occurrence]) -> None:
    assert {n for n, o in demo.items() if o.direct} == {"express", "lodash", "minimist"}


def test_fr_di_07_demo_scopes(demo: dict[str, Occurrence]) -> None:
    assert demo["minimist"].scope is Scope.DEV
    assert demo["express"].scope is Scope.PROD
    assert demo["qs"].scope is Scope.PROD


def test_fr_di_08_demo_shortest_path_and_other_paths(demo: dict[str, Occurrence]) -> None:
    assert demo["qs"].path == ("express", "qs")
    assert demo["qs"].other_paths == 1  # also via body-parser
    assert demo["lodash"].path == ("lodash",)


def test_fr_di_05_version_1_rejected_with_notice() -> None:
    result = parse_package_lock(json.dumps({"lockfileVersion": 1, "dependencies": {}}), "l")
    assert result.occurrences == []
    assert [n.code for n in result.notices] == ["unsupported_lockfile_version"]


def test_fr_di_05_invalid_json_gives_notice() -> None:
    assert parse_package_lock("{", "l").notices[0].code == "unreadable_lockfile"


def test_fr_di_05_skips_root_links_and_entries_without_version() -> None:
    text = _lock(
        {
            "": {"name": "p", "dependencies": {"a": "^1", "ws": "*"}},
            "node_modules/a": {"version": "1.0.0"},
            "node_modules/ws": {"resolved": "packages/ws", "link": True},
            "packages/ws": {"name": "ws", "version": "0.0.1"},
            "node_modules/broken": {},
        },
        version=2,
    )
    assert [o.component.name for o in parse_package_lock(text, "l").occurrences] == ["a"]


def test_fr_di_06_nested_copy_of_direct_name_is_not_direct() -> None:
    text = _lock(
        {
            "": {"dependencies": {"a": "1", "b": "1"}},
            "node_modules/a": {"version": "1.0.0", "dependencies": {"b": "2"}},
            "node_modules/a/node_modules/b": {"version": "2.0.0"},
            "node_modules/b": {"version": "1.0.0"},
        }
    )
    result = parse_package_lock(text, "l").occurrences
    direct = {(o.component.name, o.component.version, o.direct) for o in result}
    assert ("b", "2.0.0", False) in direct
    assert ("b", "1.0.0", True) in direct


def test_fr_di_07_dev_optional_and_devoptional() -> None:
    text = _lock(
        {
            "": {"devDependencies": {"d": "1"}, "dependencies": {"o": "1", "x": "1"}},
            "node_modules/d": {"version": "1.0.0", "dev": True},
            "node_modules/o": {"version": "1.0.0", "optional": True},
            "node_modules/x": {"version": "1.0.0", "devOptional": True},
        }
    )
    occ = _by_name(parse_package_lock(text, "l").occurrences)
    assert occ["d"].scope is Scope.DEV
    assert occ["o"].scope is Scope.PROD and occ["o"].optional
    assert occ["x"].scope is Scope.PROD


def test_fr_di_08_resolution_prefers_nested_then_walks_up() -> None:
    text = _lock(
        {
            "": {"dependencies": {"a": "1"}},
            "node_modules/a": {"version": "1.0.0", "dependencies": {"b": "1", "c": "1"}},
            "node_modules/a/node_modules/b": {"version": "9.0.0"},
            "node_modules/b": {"version": "1.0.0"},
            "node_modules/c": {"version": "1.0.0"},
        }
    )
    occ = {
        (o.component.name, o.component.version): o
        for o in parse_package_lock(text, "l").occurrences
    }
    assert occ[("b", "9.0.0")].path == ("a", "b")
    assert occ[("b", "1.0.0")].path == ()  # installed but not reachable
    assert occ[("c", "1.0.0")].path == ("a", "c")


def test_fr_di_08_equal_length_paths_alphabetical() -> None:
    text = _lock(
        {
            "": {"dependencies": {"zeta": "1", "alpha": "1"}},
            "node_modules/zeta": {"version": "1.0.0", "dependencies": {"t": "1"}},
            "node_modules/alpha": {"version": "1.0.0", "dependencies": {"t": "1"}},
            "node_modules/t": {"version": "1.0.0"},
        }
    )
    occ = _by_name(parse_package_lock(text, "l").occurrences)
    assert occ["t"].path == ("alpha", "t")
    assert occ["t"].other_paths == 1


def test_fr_di_01_scoped_package_and_alias_name() -> None:
    text = _lock(
        {
            "": {"dependencies": {"@Babel/Core": "7", "alias": "npm:real@1"}},
            "node_modules/@Babel/Core": {"version": "7.20.0"},
            "node_modules/alias": {"name": "real", "version": "1.0.0"},
        }
    )
    purls = {o.component.purl for o in parse_package_lock(text, "l").occurrences}
    assert purls == {"pkg:npm/%40babel/core@7.20.0", "pkg:npm/real@1.0.0"}


def test_fr_di_08_cycles_terminate() -> None:
    text = _lock(
        {
            "": {"dependencies": {"a": "1"}},
            "node_modules/a": {"version": "1.0.0", "dependencies": {"b": "1"}},
            "node_modules/b": {"version": "1.0.0", "dependencies": {"a": "1"}},
        }
    )
    assert _by_name(parse_package_lock(text, "l").occurrences)["b"].path == ("a", "b")


def test_fr_di_05_real_typescript_lockfile() -> None:
    text = (LOCKFILES / "real" / "typescript_package-lock.json").read_text(encoding="utf-8")
    result = parse_package_lock(text, "package-lock.json")
    assert len(result.occurrences) == 379  # entries under node_modules with version, no links
    assert all(o.path for o in result.occurrences if o.direct)
    assert sum(o.scope is Scope.DEV for o in result.occurrences) > 300
