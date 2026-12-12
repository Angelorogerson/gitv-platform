"""Parser for package-lock.json, lockfileVersion 2 and 3 (FR-DI-05 to FR-DI-08)."""

import json
from typing import Any

from gitv.domain.dependencies.graph import shortest_paths
from gitv.domain.dependencies.models import Ecosystem, Notice, Occurrence, ParseResult, Scope
from gitv.domain.dependencies.normalize import make_component

_SUPPORTED_VERSIONS = (2, 3)
_MARKER = "node_modules/"
_DEP_FIELDS = ("dependencies", "optionalDependencies", "peerDependencies")
_ROOT_FIELDS = ("dependencies", "devDependencies", "optionalDependencies")


def _name_from_key(key: str) -> str:
    return key[key.rindex(_MARKER) + len(_MARKER) :]


def _resolve(packages: dict[str, Any], from_key: str, dep: str) -> str | None:
    """Node's lookup: own node_modules first, then each parent folder upwards."""
    base = from_key
    while True:
        candidate = f"{base}/{_MARKER}{dep}" if base else f"{_MARKER}{dep}"
        if candidate in packages:
            return candidate
        if not base:
            return None
        cut = base.rfind(f"/{_MARKER}")
        base = base[:cut] if cut >= 0 else ""


def parse_package_lock(text: str, lockfile: str) -> ParseResult:
    result = ParseResult()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        result.notices.append(Notice("unreadable_lockfile", "invalid JSON", lockfile))
        return result
    version = data.get("lockfileVersion") if isinstance(data, dict) else None
    packages = data.get("packages") if isinstance(data, dict) else None
    if version not in _SUPPORTED_VERSIONS or not isinstance(packages, dict):
        result.notices.append(
            Notice("unsupported_lockfile_version", f"lockfileVersion {version}", lockfile)
        )
        return result

    root = packages.get("", {})
    root_deps = {name for f in _ROOT_FIELDS for name in root.get(f, {}) or {}}

    installed: dict[str, dict[str, Any]] = {}
    for key, entry in packages.items():
        if not key or _MARKER not in key or not isinstance(entry, dict):
            continue  # project itself and workspace folders
        if entry.get("link") or not entry.get("version"):
            continue  # FR-DI-05
        installed[key] = entry

    edges: dict[str, list[str]] = {}
    for key, entry in [("", root), *packages.items()]:
        if key and key not in installed:
            continue
        targets: list[str] = []
        for field in _DEP_FIELDS:
            for dep in entry.get(field, {}) or {}:
                resolved = _resolve(installed, key, dep)
                if resolved is not None:
                    targets.append(resolved)
        edges[key] = targets

    direct_keys = [k for k in installed if k == f"{_MARKER}{_name_from_key(k)}"]
    direct_keys = [k for k in direct_keys if _name_from_key(k) in root_deps]
    paths = shortest_paths(
        direct_keys, edges, lambda k: installed[k].get("name") or _name_from_key(k)
    )

    for key, entry in installed.items():
        name = entry.get("name") or _name_from_key(key)
        component = make_component(Ecosystem.NPM, name, str(entry["version"]))
        if not component.parsable:
            result.notices.append(Notice("unparsable_version", component.purl, lockfile))
        info = paths.get(key)
        result.occurrences.append(
            Occurrence(
                component=component,
                lockfile=lockfile,
                direct=key in direct_keys,
                scope=Scope.DEV if entry.get("dev") else Scope.PROD,
                optional=bool(entry.get("optional")),
                path=info.path if info else (),
                other_paths=info.other_paths if info else 0,
            )
        )
    return result
