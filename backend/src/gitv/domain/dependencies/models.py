"""Dependency model shared by all lockfile parsers (FR-DI)."""

from dataclasses import dataclass, field
from enum import StrEnum


class Ecosystem(StrEnum):
    NPM = "npm"
    PYPI = "PyPI"  # spelling used by OSV


class Scope(StrEnum):
    PROD = "prod"
    DEV = "dev"


class LockfileKind(StrEnum):
    PACKAGE_LOCK = "package-lock.json"
    UV_LOCK = "uv.lock"
    REQUIREMENTS = "requirements.txt"

    @property
    def ecosystem(self) -> Ecosystem:
        return Ecosystem.NPM if self is LockfileKind.PACKAGE_LOCK else Ecosystem.PYPI


@dataclass(frozen=True, slots=True)
class Component:
    """One package version, independent of where it occurs (FR-DI-04, FR-DI-11)."""

    ecosystem: Ecosystem
    name: str  # normalized (FR-DI-01, FR-DI-02)
    version: str
    purl: str
    parsable: bool  # False: stored, but not matched against advisories (FR-DI-03)


@dataclass(frozen=True, slots=True)
class Occurrence:
    """Where a component occurs in one lockfile."""

    component: Component
    lockfile: str
    direct: bool
    scope: Scope
    optional: bool = False
    path: tuple[str, ...] = ()  # package names from the project to the package; () = unknown
    other_paths: int = 0


@dataclass(frozen=True, slots=True)
class Notice:
    """A hint shown with the scan; never an error (FR-RC-04, FR-DI-03, FR-DI-10)."""

    code: str
    detail: str
    lockfile: str | None = None


@dataclass(slots=True)
class ParseResult:
    occurrences: list[Occurrence] = field(default_factory=list)
    notices: list[Notice] = field(default_factory=list)
