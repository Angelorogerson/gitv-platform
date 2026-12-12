"""FR-DI-01 to FR-DI-04."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gitv.domain.dependencies.models import Ecosystem
from gitv.domain.dependencies.normalize import (
    is_parsable_version,
    make_component,
    make_purl,
    normalize_name,
)


def test_fr_di_01_npm_name_lowercase_scope_kept() -> None:
    assert normalize_name(Ecosystem.NPM, "@Babel/Core") == "@babel/core"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Flask_SQLAlchemy", "flask-sqlalchemy"),
        ("zope.interface", "zope-interface"),
        ("a__b--c..d", "a-b-c-d"),
        ("Requests", "requests"),
    ],
)
def test_fr_di_02_pypi_pep503(raw: str, expected: str) -> None:
    assert normalize_name(Ecosystem.PYPI, raw) == expected


@given(st.from_regex(r"[A-Za-z0-9][A-Za-z0-9._-]{0,30}", fullmatch=True))
def test_fr_di_02_normalization_is_idempotent(name: str) -> None:
    once = normalize_name(Ecosystem.PYPI, name)
    assert normalize_name(Ecosystem.PYPI, once) == once


@pytest.mark.parametrize(
    ("ecosystem", "version", "ok"),
    [
        (Ecosystem.NPM, "4.17.21", True),
        (Ecosystem.NPM, "1.0.0-beta.2+build.5", True),
        (Ecosystem.NPM, "1.0", False),
        (Ecosystem.NPM, "latest", False),
        (Ecosystem.PYPI, "2.25.1", True),
        (Ecosystem.PYPI, "1.0rc1", True),
        (Ecosystem.PYPI, "2024.1.post1.dev3", True),
        (Ecosystem.PYPI, "not-a-version", False),
    ],
)
def test_fr_di_03_version_parsable(ecosystem: Ecosystem, version: str, ok: bool) -> None:
    assert is_parsable_version(ecosystem, version) is ok


def test_fr_di_03_unparsable_version_is_kept_but_flagged() -> None:
    component = make_component(Ecosystem.NPM, "x", "github:user/x")
    assert component.version == "github:user/x"
    assert component.parsable is False


@pytest.mark.parametrize(
    ("ecosystem", "name", "version", "purl"),
    [
        (Ecosystem.NPM, "@babel/core", "7.20.0", "pkg:npm/%40babel/core@7.20.0"),
        (Ecosystem.NPM, "lodash", "4.17.20", "pkg:npm/lodash@4.17.20"),
        (Ecosystem.PYPI, "Flask_SQLAlchemy", "3.0.2", "pkg:pypi/flask-sqlalchemy@3.0.2"),
        (Ecosystem.PYPI, "torch", "2.1.0+cpu", "pkg:pypi/torch@2.1.0%2Bcpu"),
    ],
)
def test_fr_di_04_package_url(ecosystem: Ecosystem, name: str, version: str, purl: str) -> None:
    assert make_purl(ecosystem, name, version) == purl
