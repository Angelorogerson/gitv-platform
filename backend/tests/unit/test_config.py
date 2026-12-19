from pathlib import Path

import pytest
from pydantic import ValidationError

from gitv.config import Settings


def test_settings_start_without_env_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)  # no .env here
    monkeypatch.delenv("GITV_ENVIRONMENT", raising=False)
    monkeypatch.delenv("GITV_DATABASE_URL", raising=False)

    settings = Settings()

    assert settings.environment == "development"
    assert settings.database_url is None


def test_settings_read_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITV_ENVIRONMENT", "production")

    assert Settings().environment == "production"


def test_fakes_are_refused_in_production() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production", fake_repos_dir="x")


def test_fakes_allowed_in_development() -> None:
    assert Settings(environment="development", fake_osv_dir="x").fake_osv_dir == "x"


def test_fake_login_is_refused_in_production() -> None:
    with pytest.raises(ValueError, match="fake adapters"):
        Settings(environment="production", fake_login="alice")
