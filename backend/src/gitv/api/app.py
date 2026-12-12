"""FastAPI application entry point.

Phase 0 only exposes ``/health`` so the deployment can be checked online
(04 Phase 0, AP-0.6). Readiness with a database check (``/ready``) follows with
the database adapter.
"""

from fastapi import FastAPI

from gitv import __version__
from gitv.config import get_settings


def create_app() -> FastAPI:
    """Build the application."""
    settings = get_settings()
    is_production = settings.environment == "production"
    application = FastAPI(
        title="GitV",
        version=__version__,
        docs_url=None if is_production else "/docs",
        redoc_url=None,
    )

    @application.get("/health", tags=["operations"])
    def health() -> dict[str, str]:
        """Liveness: the process is up and answers."""
        return {"status": "ok", "version": __version__}

    return application


app = create_app()
