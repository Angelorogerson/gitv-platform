"""Application settings.

All configuration comes from environment variables (prefix ``GITV_``), so the
same Docker image runs locally and on the host (03, ADR-0003). Every value has a
safe default: the app must start without a ``.env`` file.
"""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings read from environment variables."""

    model_config = SettingsConfigDict(env_prefix="GITV_", env_file=".env", extra="ignore")

    environment: Literal["development", "production"] = "development"
    database_url: str | None = None
    github_token: SecretStr | None = None  # optional, raises the GitHub quota


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
