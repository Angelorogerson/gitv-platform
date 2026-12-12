"""Show the dependencies GitV reads from a repository (AP-1.7).

Usage:
  python -m gitv.tools.inspect https://github.com/{owner}/{repo}
  python -m gitv.tools.inspect --folder PATH   (a local checkout, no network)
"""

import argparse
import asyncio
from collections import Counter
from pathlib import Path

from gitv.adapters.fakes.repository_host import FolderRepositoryHost
from gitv.adapters.github.client import GitHubRepositoryHost
from gitv.config import get_settings
from gitv.domain.dependencies.parse import unique_components
from gitv.domain.repository.ref import RepoRef, parse_repo_url
from gitv.services.collect import CollectedDependencies, collect_dependencies


def render(collected: CollectedDependencies) -> str:
    lines = [
        f"Repository {collected.repository.ref.full_name} @ {collected.commit_sha[:12]}",
        f"Lockfiles: {', '.join(collected.lockfiles) or 'none'}",
        "",
        f"{'package':<32} {'version':<14} {'direct':<7} {'scope':<5} path",
    ]
    for o in sorted(collected.occurrences, key=lambda o: (o.lockfile, o.component.name)):
        path = " > ".join(o.path) if o.path else "-"
        if o.other_paths:
            path += f" (+{o.other_paths})"
        flag = "yes" if o.direct else "no"
        lines.append(
            f"{o.component.name:<32} {o.component.version:<14} {flag:<7} {o.scope:<5} {path}"
        )
    occurrences = collected.occurrences
    scopes = Counter(o.scope.value for o in occurrences)
    unique = len(unique_components(occurrences))
    direct = sum(o.direct for o in occurrences)
    lines += [
        "",
        f"Occurrences {len(occurrences)}, unique components {unique}, direct {direct}, "
        f"prod {scopes['prod']}, dev {scopes['dev']}",
    ]
    lines += [f"Notice {n.code}: {n.detail}" for n in collected.notices]
    lines += [f"Not supported: {p}" for p in collected.unsupported]
    return "\n".join(lines)


async def _run(args: argparse.Namespace) -> str:
    if args.folder:
        folder = Path(args.folder).resolve()
        host = FolderRepositoryHost(folder.parent.parent)
        ref = RepoRef(owner=folder.parent.name, name=folder.name)
        return render(await collect_dependencies(host, ref))
    token = get_settings().github_token
    async with GitHubRepositoryHost.create_client() as client:
        github = GitHubRepositoryHost(client, token.get_secret_value() if token else None)
        return render(await collect_dependencies(github, parse_repo_url(args.url)))


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m gitv.tools.inspect")
    parser.add_argument("url", nargs="?")
    parser.add_argument("--folder")
    args = parser.parse_args()
    if not args.url and not args.folder:
        parser.error("give a repository URL or --folder")
    print(asyncio.run(_run(args)))


if __name__ == "__main__":
    main()
