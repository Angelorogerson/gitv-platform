"""FR-DI-09 (uv.lock), format checked on 12.12.2026."""

from pathlib import Path

import pytest

from gitv.domain.dependencies.models import Occurrence, Scope
from gitv.domain.dependencies.uv_lock import parse_uv_lock

LOCKFILES = Path(__file__).parents[1] / "fixtures" / "lockfiles"


def _parse(name: str) -> list[Occurrence]:
    return parse_uv_lock((LOCKFILES / name).read_text(encoding="utf-8"), "uv.lock").occurrences


@pytest.fixture(scope="module")
def demo() -> dict[str, Occurrence]:
    return {o.component.name: o for o in _parse("demo-python/uv.lock")}


def test_fr_di_09_demo_count_equals_uv_tree(demo: dict[str, Occurrence]) -> None:
    assert len(demo) == 16  # uv tree, unique packages without the project, 12.12.2026
    assert "demo-inventory" not in demo


def test_fr_di_09_demo_direct(demo: dict[str, Occurrence]) -> None:
    assert {n for n, o in demo.items() if o.direct} == {"requests", "black", "pytest"}


def test_fr_di_09_demo_scopes(demo: dict[str, Occurrence]) -> None:
    assert demo["urllib3"].scope is Scope.PROD
    assert demo["click"].scope is Scope.DEV
    assert demo["black"].scope is Scope.DEV


def test_fr_di_09_demo_paths(demo: dict[str, Occurrence]) -> None:
    assert demo["urllib3"].path == ("requests", "urllib3")
    assert demo["click"].path == ("black", "click")


SMALL = """
version = 1
[[package]]
name = "app"
version = "0.1.0"
source = { virtual = "." }
dependencies = [{ name = "web", extra = ["speed"] }]

[package.dev-dependencies]
test = [{ name = "Py_Test" }, { name = "shared" }]

[[package]]
name = "web"
version = "1.0"
source = { registry = "https://pypi.org/simple" }
dependencies = [{ name = "shared" }]

[package.optional-dependencies]
speed = [{ name = "fastlib" }]

[[package]]
name = "fastlib"
version = "2.0"
source = { registry = "https://pypi.org/simple" }

[[package]]
name = "shared"
version = "3.0"
source = { registry = "https://pypi.org/simple" }

[[package]]
name = "py-test"
version = "8.0"
source = { registry = "https://pypi.org/simple" }
"""


def test_fr_di_09_virtual_project_extras_and_prod_wins_over_dev() -> None:
    occ = {o.component.name: o for o in parse_uv_lock(SMALL, "uv.lock").occurrences}
    assert set(occ) == {"web", "fastlib", "shared", "py-test"}
    assert occ["fastlib"].scope is Scope.PROD  # pulled in by extra "speed"
    assert occ["shared"].scope is Scope.PROD  # dev group and prod: prod wins
    assert occ["shared"].direct  # named directly by the dev group
    assert occ["py-test"].scope is Scope.DEV


def test_fr_di_09_invalid_toml_gives_notice() -> None:
    assert parse_uv_lock("[[package", "uv.lock").notices[0].code == "unreadable_lockfile"


def test_fr_di_09_real_flask_lock() -> None:
    occ = _parse("real/flask_uv.lock")
    assert len(occ) == 78  # 79 entries minus the project
    names = {o.component.name for o in occ if o.direct and o.scope is Scope.PROD}
    assert {"blinker", "click", "itsdangerous", "jinja2", "markupsafe", "werkzeug"} <= names


def test_fr_di_09_real_workspace_member_is_project() -> None:
    occ = _parse("real/fastapi-template_uv.lock")
    names = {o.component.name for o in occ}
    assert "app" not in names  # workspace member with source editable = "backend"
    assert any(o.direct and o.component.name == "fastapi" for o in occ)
