"""Parser for pinned requirements.txt (FR-DI-10)."""

import re

from gitv.domain.dependencies.models import Ecosystem, Notice, Occurrence, ParseResult, Scope
from gitv.domain.dependencies.normalize import make_component

_PINNED = re.compile(
    r"(?P<name>[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)\s*(?:\[[^\]]*\])?\s*"
    r"==\s*(?P<version>[^\s;=]+)\s*(?:;.*)?"
)
_HASH_OPTION = re.compile(r"\s--hash[=\s]\S+")


def _logical_lines(text: str) -> list[str]:
    lines: list[str] = []
    buffer = ""
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.endswith("\\"):
            buffer += line[:-1] + " "
            continue
        lines.append(buffer + line)
        buffer = ""
    if buffer:
        lines.append(buffer)
    return lines


def parse_requirements(text: str, lockfile: str) -> ParseResult:
    result = ParseResult()
    not_evaluated = 0
    for line in _logical_lines(text):
        line = _HASH_OPTION.sub("", " " + line.split(" #", 1)[0]).strip()
        if not line or line.startswith("#"):
            continue
        match = _PINNED.fullmatch(line)
        if match is None:  # -r, -e, URLs, ranges, ===, unpinned names
            not_evaluated += 1
            continue
        component = make_component(Ecosystem.PYPI, match["name"], match["version"])
        if not component.parsable:
            result.notices.append(Notice("unparsable_version", component.purl, lockfile))
        result.occurrences.append(
            Occurrence(component=component, lockfile=lockfile, direct=True, scope=Scope.PROD)
        )
    if not_evaluated:
        result.notices.append(Notice("not_evaluated", f"{not_evaluated} lines", lockfile))
    return result
