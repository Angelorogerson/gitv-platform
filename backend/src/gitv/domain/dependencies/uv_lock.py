"""Parser for uv.lock (FR-DI-09, format checked on 12.12.2026, see 02)."""

import tomllib
from typing import Any

from gitv.domain.dependencies.graph import reachable, shortest_paths
from gitv.domain.dependencies.models import Ecosystem, Notice, Occurrence, ParseResult, Scope
from gitv.domain.dependencies.normalize import make_component, normalize_name

_LOCAL_SOURCES = ("editable", "virtual", "directory", "path")
Key = tuple[str, str]  # (normalized name, version)


def _is_local(entry: dict[str, Any]) -> bool:
    source = entry.get("source", {})
    return isinstance(source, dict) and any(k in source for k in _LOCAL_SOURCES)


def parse_uv_lock(text: str, lockfile: str) -> ParseResult:
    result = ParseResult()
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        result.notices.append(Notice("unreadable_lockfile", "invalid TOML", lockfile))
        return result
    entries = [e for e in data.get("package", []) if isinstance(e, dict) and "name" in e]

    by_name: dict[str, list[Key]] = {}
    entry_of: dict[Key, dict[str, Any]] = {}
    for entry in entries:
        key = (normalize_name(Ecosystem.PYPI, str(entry["name"])), str(entry.get("version", "")))
        entry_of[key] = entry
        by_name.setdefault(key[0], []).append(key)

    def resolve(ref: dict[str, Any]) -> Key | None:
        candidates = by_name.get(normalize_name(Ecosystem.PYPI, str(ref.get("name", ""))), [])
        if "version" in ref:
            candidates = [k for k in candidates if k[1] == str(ref["version"])]
        return candidates[0] if len(candidates) == 1 else (candidates[0] if candidates else None)

    def targets(refs: list[Any]) -> list[Key]:
        found: list[Key] = []
        for ref in refs:
            if not isinstance(ref, dict):
                continue
            key = resolve(ref)
            if key is None:
                continue
            found.append(key)
            target = entry_of[key]
            for extra in ref.get("extra", []) or []:  # an extra pulls the target's optional deps
                found.extend(targets(target.get("optional-dependencies", {}).get(extra, [])))
        return found

    edges: dict[Key, list[Key]] = {
        k: targets(e.get("dependencies", [])) for k, e in entry_of.items()
    }
    locals_ = {k for k, e in entry_of.items() if _is_local(e)}
    if not locals_:
        result.notices.append(Notice("no_project_entry", "no local project in uv.lock", lockfile))

    prod_roots: list[Key] = []
    dev_roots: list[Key] = []
    for key in locals_:
        entry = entry_of[key]
        prod_roots += edges[key]
        for group in entry.get("optional-dependencies", {}).values():
            prod_roots += targets(group)
        for group in entry.get("dev-dependencies", {}).values():
            dev_roots += targets(group)
    prod_roots = [k for k in prod_roots if k not in locals_]
    dev_roots = [k for k in dev_roots if k not in locals_]
    graph = {k: [t for t in v if t not in locals_] for k, v in edges.items()}
    prod_reach = reachable(prod_roots, graph)
    direct = set(prod_roots) | set(dev_roots)
    paths = shortest_paths(direct, graph, lambda k: k[0])

    for key, entry in entry_of.items():
        if key in locals_:
            continue
        component = make_component(Ecosystem.PYPI, str(entry["name"]), key[1])
        if not component.parsable:
            result.notices.append(Notice("unparsable_version", component.purl, lockfile))
        info = paths.get(key)
        result.occurrences.append(
            Occurrence(
                component=component,
                lockfile=lockfile,
                direct=key in direct,
                scope=Scope.PROD if key in prod_reach or info is None else Scope.DEV,
                path=info.path if info else (),
                other_paths=info.other_paths if info else 0,
            )
        )
    return result
