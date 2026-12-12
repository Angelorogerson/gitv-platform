"""Names, versions and Package URLs (FR-DI-01 to FR-DI-04)."""

import re
from urllib.parse import quote

from packaging.version import InvalidVersion, Version

from gitv.domain.dependencies.models import Component, Ecosystem

_PEP503 = re.compile(r"[-_.]+")
# Semantic Versioning 2.0.0, official pattern.
_SEMVER = re.compile(
    r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?"
)


def normalize_name(ecosystem: Ecosystem, name: str) -> str:
    """npm: lower case, scope kept (FR-DI-01). PyPI: PEP 503 (FR-DI-02)."""
    if ecosystem is Ecosystem.PYPI:
        return _PEP503.sub("-", name).lower()
    return name.lower()


def is_parsable_version(ecosystem: Ecosystem, version: str) -> bool:
    """npm: SemVer; PyPI: PEP 440 (FR-DI-03)."""
    if ecosystem is Ecosystem.NPM:
        return _SEMVER.fullmatch(version) is not None
    try:
        Version(version)
    except InvalidVersion:
        return False
    return True


def make_purl(ecosystem: Ecosystem, name: str, version: str) -> str:
    """Package URL, e.g. pkg:npm/%40babel/core@7.20.0 (FR-DI-04)."""
    normalized = normalize_name(ecosystem, name)
    encoded_version = quote(version, safe=".-_~")
    if ecosystem is Ecosystem.NPM:
        if normalized.startswith("@") and "/" in normalized:
            scope, _, base = normalized.partition("/")
            return f"pkg:npm/{quote(scope, safe='')}/{quote(base, safe='.-_~')}@{encoded_version}"
        return f"pkg:npm/{quote(normalized, safe='.-_~')}@{encoded_version}"
    return f"pkg:pypi/{normalized}@{encoded_version}"


def make_component(ecosystem: Ecosystem, name: str, version: str) -> Component:
    return Component(
        ecosystem=ecosystem,
        name=normalize_name(ecosystem, name),
        version=version,
        purl=make_purl(ecosystem, name, version),
        parsable=is_parsable_version(ecosystem, version),
    )
