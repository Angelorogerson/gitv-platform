"""FR-RC-04, FR-RC-05, FR-DI-12."""

from gitv.domain.dependencies.discovery import MAX_BYTES, TreeEntry, discover
from gitv.domain.dependencies.models import LockfileKind


def test_fr_rc_04_finds_lockfiles_in_whole_tree() -> None:
    result = discover(
        [
            TreeEntry("package-lock.json", 10),
            TreeEntry("services/api/uv.lock", 10),
            TreeEntry("tools/requirements.txt", 10),
            TreeEntry("README.md", 10),
        ]
    )
    assert [(r.path, r.kind) for r in result.lockfiles] == [
        ("package-lock.json", LockfileKind.PACKAGE_LOCK),
        ("services/api/uv.lock", LockfileKind.UV_LOCK),
        ("tools/requirements.txt", LockfileKind.REQUIREMENTS),
    ]


def test_fr_rc_04_skips_vendor_folders() -> None:
    result = discover(
        [
            TreeEntry("node_modules/x/package-lock.json", 1),
            TreeEntry("a/vendor/requirements.txt", 1),
            TreeEntry(".venv/uv.lock", 1),
            TreeEntry("vendor.txt/uv.lock", 1),
        ]
    )
    assert [r.path for r in result.lockfiles] == ["vendor.txt/uv.lock"]


def test_fr_rc_04_too_large_file_is_a_notice() -> None:
    result = discover([TreeEntry("package-lock.json", MAX_BYTES + 1)])
    assert result.lockfiles == []
    assert [n.code for n in result.notices] == ["lockfile_too_large"]


def test_fr_rc_04_limit_of_20_lockfiles() -> None:
    result = discover([TreeEntry(f"p{i:02d}/uv.lock", 1) for i in range(23)])
    assert len(result.lockfiles) == 20
    assert [n.code for n in result.notices] == ["too_many_lockfiles"] * 3


def test_fr_rc_05_no_supported_manifests_lists_unsupported() -> None:
    result = discover([TreeEntry("yarn.lock", 1), TreeEntry("api/poetry.lock", 1)])
    assert result.no_supported_manifests
    assert result.unsupported == ["api/poetry.lock", "yarn.lock"]


def test_fr_di_12_uv_lock_wins_over_requirements_in_same_folder() -> None:
    result = discover(
        [
            TreeEntry("api/uv.lock", 1),
            TreeEntry("api/requirements.txt", 1),
            TreeEntry("requirements.txt", 1),
        ]
    )
    assert [r.path for r in result.lockfiles] == ["api/uv.lock", "requirements.txt"]
    assert [n.code for n in result.notices] == ["superseded_by_uv_lock"]
