"""FR-RC-01, FR-RC-02 (cases from 15 Teil D)."""

import dataclasses

import pytest

from gitv.domain.repository.ref import InvalidRepositoryUrlError, RepoRef, parse_repo_url

LONG = "a" * 100

VALID = [
    ("G1", "https://github.com/octo/demo", "octo", "demo"),
    ("G2", "https://github.com/octo/demo/", "octo", "demo"),
    ("G3", "https://github.com/octo/demo.git", "octo", "demo"),
    ("G4", "https://github.com/octo/demo.git/", "octo", "demo"),
    ("G5", "https://github.com/my-org/my_repo.v2", "my-org", "my_repo.v2"),
    ("G6", "https://github.com/a/b", "a", "b"),
    ("G7", f"https://github.com/octo/{LONG}", "octo", LONG),
    ("G8", "https://github.com/Octo/Demo", "Octo", "Demo"),
    ("G9", f"https://github.com/octo/{LONG}.git", "octo", LONG),
]

INVALID = [
    ("U1", ""),
    ("U2", "octo/demo"),
    ("U3", "http://github.com/octo/demo"),
    ("U4", "https://gitlab.com/octo/demo"),
    ("U5", "https://github.com.evil.example/octo/demo"),
    ("U6", "https://evil.example/github.com/octo/demo"),
    ("U7", "https://user@github.com/octo/demo"),
    ("U8", "https://github.com@evil.example/octo/demo"),
    ("U9", "https://github.com:443/octo/demo"),
    ("U10", "https://140.82.121.4/octo/demo"),
    ("U11", "https://www.github.com/octo/demo"),
    ("U12", "HTTPS://GITHUB.COM/octo/demo"),
    ("U13", "https://github.com/octo"),
    ("U14", "https://github.com/octo/demo/tree/main"),
    ("U15", "https://github.com/octo/demo?tab=readme"),
    ("U16", "https://github.com/octo/demo#readme"),
    ("U17", "https://github.com/oc%74o/demo"),
    ("U18", "https://github.com/octo/de mo"),
    ("U19", f"https://github.com/octo/{LONG}a"),
    ("U20", "https://github.com/../demo"),
    ("U21", "https://github.com/octo/.."),
    ("U22", "https://github.com/octo/demo\n"),
    ("U23", " https://github.com/octo/demo"),
    ("U24", "https://github.com/\u043ecto/demo"),
    ("U26", "https://github.com/octo/demo//"),
    ("U27", "https://github.com/./demo"),
    ("U28", "https://github.com/octo/.git"),
]


@pytest.mark.parametrize(("case", "url", "owner", "name"), VALID, ids=[c[0] for c in VALID])
def test_fr_rc_01_accepts_valid_github_urls(case: str, url: str, owner: str, name: str) -> None:
    assert parse_repo_url(url) == RepoRef(owner=owner, name=name)


@pytest.mark.parametrize(("case", "url"), INVALID, ids=[c[0] for c in INVALID])
def test_fr_rc_01_rejects_invalid_urls(case: str, url: str) -> None:
    with pytest.raises(InvalidRepositoryUrlError) as info:
        parse_repo_url(url)
    assert info.value.code == "invalid_repository_url"


def test_fr_rc_01_strips_git_suffix_only_once() -> None:
    # U25: "demo.git.git" -> repository named "demo.git" (pattern allows dots).
    assert parse_repo_url("https://github.com/octo/demo.git.git").name == "demo.git"


def test_fr_rc_01_error_message_does_not_echo_input() -> None:
    with pytest.raises(InvalidRepositoryUrlError) as info:
        parse_repo_url("https://evil.example/<script>")
    assert "evil" not in info.value.message
    assert "<script>" not in info.value.message


def test_fr_rc_02_repo_ref_holds_no_url() -> None:
    fields = {f.name for f in dataclasses.fields(RepoRef)}
    assert fields == {"owner", "name"}
    assert str(parse_repo_url("https://github.com/octo/demo")) == "octo/demo"
