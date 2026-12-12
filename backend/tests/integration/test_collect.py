"""FR-RC-03 to FR-RC-05 with the folder fake: the Phase-1 gate on the demo repos."""

import shutil
from pathlib import Path

import pytest

from gitv.adapters.fakes.repository_host import FolderRepositoryHost
from gitv.domain.repository.ref import RepoRef
from gitv.ports.repository_host import RepositoryNotFoundError
from gitv.services.collect import collect_dependencies
from gitv.tools.inspect import render

LOCKFILES = Path(__file__).parents[1] / "fixtures" / "lockfiles"


@pytest.fixture
def host(tmp_path: Path) -> FolderRepositoryHost:
    npm = tmp_path / "demo" / "npm"
    python = tmp_path / "demo" / "python" / "service"
    empty = tmp_path / "demo" / "empty"
    for folder in (npm / "node_modules" / "x", python, empty):
        folder.mkdir(parents=True)
    shutil.copy(LOCKFILES / "demo-npm" / "package-lock.json", npm)
    (npm / "node_modules" / "x" / "package-lock.json").write_text("{}")
    shutil.copy(LOCKFILES / "demo-python" / "uv.lock", python)
    (python / "requirements.txt").write_text("requests==2.25.1\n")
    (empty / "yarn.lock").write_text("")
    return FolderRepositoryHost(tmp_path)


async def test_phase_1_gate_npm_demo(host: FolderRepositoryHost) -> None:
    result = await collect_dependencies(host, RepoRef("demo", "npm"))
    assert result.lockfiles == ["package-lock.json"]
    assert len(result.occurrences) == 52
    assert sum(o.direct for o in result.occurrences) == 3
    assert host.file_reads == ["package-lock.json"]  # node_modules skipped


async def test_phase_1_gate_python_demo_uv_lock_wins(host: FolderRepositoryHost) -> None:
    result = await collect_dependencies(host, RepoRef("demo", "python"))
    assert result.lockfiles == ["service/uv.lock"]
    assert len(result.occurrences) == 16
    assert [n.code for n in result.notices] == ["superseded_by_uv_lock"]


async def test_fr_rc_05_no_supported_manifests(host: FolderRepositoryHost) -> None:
    result = await collect_dependencies(host, RepoRef("demo", "empty"))
    assert result.no_supported_manifests
    assert result.unsupported == ["yarn.lock"]


async def test_fr_rc_03_commit_sha_is_recorded(host: FolderRepositoryHost) -> None:
    result = await collect_dependencies(host, RepoRef("demo", "npm"))
    assert len(result.commit_sha) == 40


async def test_fr_rc_06_missing_repository(host: FolderRepositoryHost) -> None:
    with pytest.raises(RepositoryNotFoundError):
        await collect_dependencies(host, RepoRef("demo", "missing"))


async def test_inspect_table_lists_packages(host: FolderRepositoryHost) -> None:
    text = render(await collect_dependencies(host, RepoRef("demo", "npm")))
    assert "qs" in text and "express > qs (+1)" in text
    assert "Occurrences 52, unique components 52, direct 3" in text
