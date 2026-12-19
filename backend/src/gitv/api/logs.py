"""JSON logs without secrets (SEC-14, AP-7.2).

- One line per request: method, path without query, status, duration, shortened address.
- Never logged: query strings, headers, cookies, tokens, request or response bodies.
- The address is cut to its network (IPv4 /24, IPv6 /48); the rate limit uses a hash instead.
"""

import ipaddress
import json
import logging
import time
from datetime import UTC, datetime
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

ACCESS = "gitv.access"
_SECRET_WORDS = ("authorization", "cookie", "token", "secret", "password", "private_key")


def short_address(address: str | None) -> str:
    """192.0.2.17 becomes 192.0.2.0/24; 2001:db8:1:2::5 becomes 2001:db8:1::/48."""
    if not address:
        return "unknown"
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return "unknown"
    prefix = 24 if ip.version == 4 else 48
    return str(ipaddress.ip_network(f"{ip}/{prefix}", strict=False))


def _forwarded(request: Request, hops: int) -> str | None:
    if hops > 0:
        parts = [
            p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()
        ]
        if len(parts) >= hops:
            return parts[-hops]
    return request.client.host if request.client else None


class JsonFormatter(logging.Formatter):
    """One JSON object per line; extra fields with secret-looking names are dropped."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat().replace("+00:00", "Z"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            for key, value in fields.items():
                if not any(word in key.lower() for word in _SECRET_WORDS):
                    entry[key] = value
        if record.exc_info and record.exc_info[0] is not None:
            entry["error"] = record.exc_info[0].__name__  # type only: messages may hold data
        return json.dumps(entry, ensure_ascii=False, sort_keys=True)


def configure(production: bool) -> None:
    """JSON to stderr in production; uvicorn's own access log is replaced by ``RequestLog``."""
    if not production:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers[:] = []
        logger.propagate = True
    access = logging.getLogger("uvicorn.access")
    access.handlers[:] = []
    access.propagate = False
    access.disabled = True  # it would log the query string and the full address


class RequestLog(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, trusted_proxy_hops: int) -> None:
        super().__init__(app)
        self._hops = trusted_proxy_hops
        self._log = logging.getLogger(ACCESS)

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            if request.url.path not in ("/health", "/api/v1/health"):
                self._log.info(
                    "request",
                    extra={
                        "fields": {
                            "method": request.method,
                            "path": request.url.path,
                            "status": status,
                            "ms": round((time.perf_counter() - start) * 1000, 1),
                            "client": short_address(_forwarded(request, self._hops)),
                        }
                    },
                )
