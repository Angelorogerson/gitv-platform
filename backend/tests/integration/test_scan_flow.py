"""Phase-3 gate with PostgreSQL: scan, store, compare, worker, audit (AP-3.1 to AP-3.4)."""

import asyncio
import json
import shutil
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine

from gitv import __version__
from gitv.adapters.fakes.advisory_source import RecordedAdvisorySource
from gitv.adapters.fakes.repository_host import FolderRepositoryHost
from gitv.adapters.postgres.store import PostgresStore
from gitv.adapters.postgres.tables import audit_events, findings, scans
from gitv.domain.audit.chain import first_break
from gitv.domain.findings.compare import compare_scans
from gitv.domain.repository.ref import RepoRef
from gitv.jobs.worker import ScanWorker
from gitv.ports.store import ScanRecord
from gitv.services.collect import resolve_head
from gitv.services.scan_service import ScanService
from tests.conftest import APP_ROLE, FixedClock

FIXTURES = Path(__file__).parents[1] / "fixtures"
DEMO = RepoRef("demo", "npm")


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    target = tmp_path / "demo" / "npm"
    target.mkdir(parents=True)
    shutil.copy(FIXTURES / "lockfiles" / "demo-npm" / "package-lock.json", target)
    return tmp_path


@pytest.fixture
def osv() -> RecordedAdvisorySource:
    return RecordedAdvisorySource(FIXTURES / "osv")


def edit_lock(folder: Path, key: str, **changes: object) -> None:
    path = folder / "demo" / "npm" / "package-lock.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["packages"][key].update(changes)
    path.write_text(json.dumps(data), encoding="utf-8")


async def queue_scan(
    store: PostgresStore, host: FolderRepositoryHost, clock: FixedClock
) -> ScanRecord:
    info, sha = await resolve_head(host, DEMO)
    repository_id = await store.upsert_repository(info)
    return await store.create_scan(repository_id, sha, "manual", __version__, clock.now())


def worker(
    engine: AsyncEngine, host: FolderRepositoryHost, osv: RecordedAdvisorySource, clock: FixedClock
) -> ScanWorker:
    store = PostgresStore(engine)
    return ScanWorker(store, ScanService(host, osv, store, clock), clock)


async def test_gate_scan_store_update_compare(
    engine: AsyncEngine, folder: Path, osv: RecordedAdvisorySource, clock: FixedClock
) -> None:
    store, host = PostgresStore(engine), FolderRepositoryHost(folder)
    first = await queue_scan(store, host, clock)
    assert await worker(engine, host, osv, clock).run_once()
    done = await store.get_scan(first.id)
    assert done is not None and (done.status, done.outcome) == ("finished", "completed")
    assert done.lockfiles == ["package-lock.json"]

    edit_lock(folder, "node_modules/lodash", version="4.17.21")
    osv.add_answer("npm", "lodash", "4.17.21", ["GHSA-xxjr-mmjv-4gpg", "GHSA-r5fr-rjxr-66jc"])
    clock.current += timedelta(minutes=1)
    second = await queue_scan(store, host, clock)
    assert second.commit_sha != first.commit_sha
    assert await worker(engine, host, osv, clock).run_once()

    before, after = await store.snapshot(first.id), await store.snapshot(second.id)
    result = compare_scans(before.findings, after.findings, before.packages, after.packages)
    assert sorted(f.key.group_key for f in result.fixed) == ["CVE-2020-28500", "CVE-2021-23337"]
    assert result.new == []
    assert len(result.unchanged) == 18
    assert [(c.name, c.old_versions, c.new_versions) for c in result.changed_packages] == [
        ("lodash", ("4.17.20",), ("4.17.21",))
    ]
    async with engine.connect() as conn:
        assert await conn.scalar(select(findings.c.id).limit(1)) is not None
        rows = (await conn.execute(select(audit_events).order_by(audit_events.c.id))).mappings()
        events = [dict(r) for r in rows]
    assert first_break(events) is None
    assert [e["type"] for e in events].count("scan_finished") == 2
    assert [e["type"] for e in events].count("finding_detected") == 20


async def test_fr_pr_07_priority_change_is_audited(
    engine: AsyncEngine, folder: Path, osv: RecordedAdvisorySource, clock: FixedClock
) -> None:
    store, host = PostgresStore(engine), FolderRepositoryHost(folder)
    await queue_scan(store, host, clock)
    await worker(engine, host, osv, clock).run_once()
    edit_lock(folder, "node_modules/lodash", dev=True)  # now dev only: one step lower
    await queue_scan(store, host, clock)
    await worker(engine, host, osv, clock).run_once()
    async with engine.connect() as conn:
        changes = (
            await conn.execute(
                select(audit_events.c.old_value, audit_events.c.new_value).where(
                    audit_events.c.type == "priority_changed"
                )
            )
        ).all()
    assert ("P1", "P3") in [tuple(c) for c in changes]  # High, direct prod with fix -> dev


async def test_fr_ra_02_audit_is_append_only(
    engine: AsyncEngine, folder: Path, osv: RecordedAdvisorySource, clock: FixedClock
) -> None:
    store, host = PostgresStore(engine), FolderRepositoryHost(folder)
    await queue_scan(store, host, clock)
    await worker(engine, host, osv, clock).run_once()
    for statement in ("UPDATE audit_events SET actor = 'x'", "DELETE FROM audit_events"):
        with pytest.raises(DBAPIError, match="append-only"):
            async with engine.begin() as conn:
                await conn.execute(text(statement))


async def test_sec_09_app_role_may_only_read_and_append_audit(
    engine: AsyncEngine,
    app_engine: AsyncEngine,
    folder: Path,
    osv: RecordedAdvisorySource,
    clock: FixedClock,
) -> None:
    """AP-5.4: the whole scan runs as gitv_app; changing history is refused by the rights."""
    del engine  # cleanup only
    store, host = PostgresStore(app_engine), FolderRepositoryHost(folder)
    await queue_scan(store, host, clock)
    await worker(app_engine, host, osv, clock).run_once()
    async with app_engine.connect() as conn:
        assert await conn.scalar(text("SELECT current_user")) == APP_ROLE
        assert await conn.scalar(select(func.count()).select_from(audit_events)) > 0
    for statement in (
        "UPDATE audit_events SET actor = 'x'",
        "DELETE FROM audit_events",
        "TRUNCATE audit_events",
        "CREATE TABLE gitv_probe (id int)",
        "DELETE FROM alembic_version",
    ):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with app_engine.begin() as conn:
                await conn.execute(text(statement))
    # SET ROLE survives a rolled back transaction on a pooled connection
    async with app_engine.connect() as conn:
        assert await conn.scalar(text("SELECT current_user")) == APP_ROLE


async def test_two_workers_never_take_the_same_scan(
    engine: AsyncEngine, folder: Path, clock: FixedClock
) -> None:
    store, host = PostgresStore(engine), FolderRepositoryHost(folder)
    info, _ = await resolve_head(host, DEMO)
    repository_id = await store.upsert_repository(info)
    for i in range(5):
        await store.create_scan(repository_id, f"{i:040d}", "manual", __version__, clock.now())
    claimed = await asyncio.gather(*(store.claim_next_scan(clock.now()) for _ in range(10)))
    ids = [c.id for c in claimed if c is not None]
    assert len(ids) == 5 and len(set(ids)) == 5


async def test_stale_running_scan_is_requeued(
    engine: AsyncEngine, folder: Path, clock: FixedClock
) -> None:
    store, host = PostgresStore(engine), FolderRepositoryHost(folder)
    scan = await queue_scan(store, host, clock)
    await store.claim_next_scan(clock.now())
    assert await store.requeue_stale(clock.now(), clock.now() - timedelta(minutes=5)) == 0
    clock.current += timedelta(minutes=6)
    assert await store.requeue_stale(clock.now(), clock.now() - timedelta(minutes=5)) == 1
    again = await store.get_scan(scan.id)
    assert again is not None and again.status == "queued"


async def test_fr_vi_07_source_down_never_stores_no_findings(
    engine: AsyncEngine, folder: Path, osv: RecordedAdvisorySource, clock: FixedClock
) -> None:
    store, host = PostgresStore(engine), FolderRepositoryHost(folder)
    scan = await queue_scan(store, host, clock)
    osv.unavailable = True
    await worker(engine, host, osv, clock).run_once()
    done = await store.get_scan(scan.id)
    assert done is not None and done.outcome == "advisory_source_unavailable"
    async with engine.connect() as conn:
        assert await conn.scalar(select(findings.c.id).limit(1)) is None


async def test_fr_rc_06_repository_gone(
    engine: AsyncEngine, folder: Path, osv: RecordedAdvisorySource, clock: FixedClock
) -> None:
    store, host = PostgresStore(engine), FolderRepositoryHost(folder)
    scan = await queue_scan(store, host, clock)
    shutil.rmtree(folder / "demo" / "npm")
    await worker(engine, host, osv, clock).run_once()
    done = await store.get_scan(scan.id)
    assert done is not None and done.outcome == "not_found_or_private"


async def test_fr_rc_05_no_supported_manifests_is_reusable(
    engine: AsyncEngine, folder: Path, osv: RecordedAdvisorySource, clock: FixedClock
) -> None:
    store, host = PostgresStore(engine), FolderRepositoryHost(folder)
    lockfile = folder / "demo" / "npm" / "package-lock.json"
    lockfile.rename(lockfile.with_name("yarn.lock"))
    scan = await queue_scan(store, host, clock)
    await worker(engine, host, osv, clock).run_once()
    done = await store.get_scan(scan.id)
    assert done is not None and done.outcome == "no_supported_manifests"
    assert done.unsupported == ["yarn.lock"]
    reused = await store.find_reusable_scan(scan.repository_id, scan.commit_sha, "manual")
    assert reused is not None and reused.id == scan.id
    async with engine.connect() as conn:
        assert await conn.scalar(select(scans.c.outcome).where(scans.c.id == scan.id)) == (
            "no_supported_manifests"
        )
