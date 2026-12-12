"""Repository host that serves repositories from a local folder (tests, inspect tool).

Layout: <root>/<owner>/<name>/... ; a missing folder behaves like a private repository.
"""

import hashlib
from pathlib import Path

from gitv.domain.dependencies.discovery import TreeEntry
from gitv.domain.repository.ref import RepoRef
from gitv.ports.repository_host import (
    FileTooLargeError,
    RepositoryInfo,
    RepositoryNotFoundError,
    Tree,
)

_IGNORED = frozenset({".git"})


class FolderRepositoryHost:
    def __init__(self, root: Path, default_branch: str = "main") -> None:
        self._root = root
        self._branch = default_branch
        self.file_reads: list[str] = []

    def _folder(self, ref: RepoRef) -> Path:
        folder = self._root / ref.owner / ref.name
        if not folder.is_dir():
            raise RepositoryNotFoundError("Repository not found or not public")
        return folder

    async def get_repository(self, ref: RepoRef) -> RepositoryInfo:
        self._folder(ref)
        return RepositoryInfo(ref=ref, default_branch=self._branch, archived=False, private=False)

    async def get_head_sha(self, ref: RepoRef, branch: str) -> str:
        digest = hashlib.sha1(usedforsecurity=False)
        for entry in (await self.list_tree(ref, "")).entries:
            digest.update(entry.path.encode())
            digest.update((self._folder(ref) / entry.path).read_bytes())
        return digest.hexdigest()

    async def list_tree(self, ref: RepoRef, sha: str) -> Tree:
        folder = self._folder(ref)
        entries = [
            TreeEntry(path=p.relative_to(folder).as_posix(), size=p.stat().st_size)
            for p in sorted(folder.rglob("*"))
            if p.is_file() and not _IGNORED.intersection(p.relative_to(folder).parts)
        ]
        return Tree(entries=entries, truncated=False)

    async def get_file(self, ref: RepoRef, sha: str, path: str, max_bytes: int) -> bytes:
        folder = self._folder(ref).resolve()
        target = (folder / path).resolve()
        if not target.is_relative_to(folder) or not target.is_file():
            raise RepositoryNotFoundError("File not found")
        if target.stat().st_size > max_bytes:
            raise FileTooLargeError(path)
        self.file_reads.append(path)
        return target.read_bytes()
