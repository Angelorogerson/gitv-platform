"""Application settings.

All configuration comes from environment variables (prefix ``GITV_``), so the
same Docker image runs locally and on the host (03, ADR-0003). Every value has a
safe default: the app must start without a ``.env`` file.
"""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings read from environment variables."""

    model_config = SettingsConfigDict(env_prefix="GITV_", env_file=".env", extra="ignore")

    environment: Literal["development", "production"] = "development"
    database_url: str | None = None
    # Role the app switches to after connecting (migration 0003, SEC-09); None keeps the owner.
    database_role: str | None = None
    github_token: SecretStr | None = None  # optional, raises the GitHub quota
    worker_enabled: bool = True  # scan worker inside the web process (ADR-0008)
    trusted_proxy_hops: int = 0  # 1 behind Render's proxy: use the last X-Forwarded-For entry
    scans_per_hour_per_ip: int = 5
    scans_per_day: int = 200
    max_queue: int = 20
    frontend_dist: str | None = None  # built frontend served at / (ADR-0003)
    # Development and E2E only: read repositories and OSV answers from folders
    # instead of GitHub and OSV (ADR-0009). Refused in production.
    fake_repos_dir: str | None = None
    fake_osv_dir: str | None = None

    @model_validator(mode="after")
    def _no_fakes_in_production(self) -> "Settings":
        if self.environment == "production" and (self.fake_repos_dir or self.fake_osv_dir):
            raise ValueError("fake adapters are not allowed in production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
