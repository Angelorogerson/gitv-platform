"""Shortest dependency path with deterministic tie-break (FR-DI-08)."""

from collections.abc import Callable, Hashable, Iterable, Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PathInfo:
    path: tuple[str, ...]  # display names from the first direct dependency to the node
    other_paths: int  # further distinct parents through which the node is reached


def shortest_paths[N: Hashable](
    roots: Iterable[N],
    edges: Mapping[N, Iterable[N]],
    label: Callable[[N], str],
) -> dict[N, PathInfo]:
    """Breadth-first search from the direct dependencies.

    Among paths of equal length the alphabetically first (by display names) wins.
    `other_paths` counts additional reachable parents (and root membership), not
    all possible paths, which can grow exponentially.
    """
    best: dict[N, tuple[str, ...]] = {}
    frontier: list[N] = []
    for root in sorted(set(roots), key=label):
        best[root] = (label(root),)
        frontier.append(root)
    parents: dict[N, set[N]] = {}
    root_set = set(best)
    while frontier:
        frontier.sort(key=lambda node: best[node])
        next_frontier: list[N] = []
        for node in frontier:
            for child in edges.get(node, ()):
                parents.setdefault(child, set()).add(node)
                if child not in best:
                    best[child] = (*best[node], label(child))
                    next_frontier.append(child)
        frontier = next_frontier
    result: dict[N, PathInfo] = {}
    for node, path in best.items():
        ways = len(parents.get(node, set()) & best.keys()) + (1 if node in root_set else 0)
        result[node] = PathInfo(path=path, other_paths=max(ways - 1, 0))
    return result


def reachable[N: Hashable](roots: Iterable[N], edges: Mapping[N, Iterable[N]]) -> set[N]:
    seen: set[N] = set()
    stack = list(roots)
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(edges.get(node, ()))
    return seen
