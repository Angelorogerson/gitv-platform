"""Domain errors carry a stable machine-readable code (see 11, code catalogue)."""


class GitvError(Exception):
    """Base class for expected, user-facing errors of the GitV core."""

    code: str = "gitv_error"
    status: int = 422  # HTTP status when the error reaches the API

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
