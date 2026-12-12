"""OSV adapter (AP-2.2, FR-VI-01, FR-VI-07).

Batch limit checked on 12.12.2026: 1000 queries are accepted, 1001 give
400 "too many queries". GitV uses 500 (docs/notes/osv.md).
"""

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from typing import Any
from urllib.parse import quote

import httpx

from gitv.domain.advisories.models import Advisory, advisory_from_osv
from gitv.domain.dependencies.models import Component
from gitv.ports.advisory_source import AdvisorySourceUnavailableError

BASE_URL = "https://api.osv.dev"
TIMEOUT_SECONDS = 10.0
ATTEMPTS = 3
_RETRY_STATUS = frozenset({429, 500, 502, 503, 504})


def _query(component: Component, page_token: str | None = None) -> dict[str, Any]:
    query: dict[str, Any] = {
        "package": {"ecosystem": component.ecosystem.value, "name": component.name},
        "version": component.version,
    }
    if page_token:
        query["page_token"] = page_token
    return query


class OsvAdvisorySource:
    def __init__(
        self,
        client: httpx.AsyncClient,
        batch_size: int = 500,
        concurrency: int = 5,
        backoff_seconds: float = 0.5,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._client = client
        self._batch_size = batch_size
        self._semaphore = asyncio.Semaphore(concurrency)
        self._backoff = backoff_seconds
        self._sleep = sleep

    @staticmethod
    def create_client() -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=TIMEOUT_SECONDS, follow_redirects=False, headers={"User-Agent": "gitv"}
        )

    async def _request(self, method: str, path: str, body: Any = None) -> Any:
        for attempt in range(ATTEMPTS):
            try:
                response = await self._client.request(method, f"{BASE_URL}{path}", json=body)
            except httpx.HTTPError:
                response = None
            if response is not None and response.status_code == 200:
                try:
                    return response.json()
                except ValueError as exc:
                    raise AdvisorySourceUnavailableError("OSV sent invalid JSON") from exc
            if response is not None and response.status_code not in _RETRY_STATUS:
                raise AdvisorySourceUnavailableError(f"OSV answered {response.status_code}")
            if attempt < ATTEMPTS - 1:
                await self._sleep(self._backoff * 2**attempt)
        raise AdvisorySourceUnavailableError("OSV is not reachable")

    async def _batch(self, queries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        data = await self._request("POST", "/v1/querybatch", {"queries": queries})
        results = data.get("results") if isinstance(data, dict) else None
        if not isinstance(results, list) or len(results) != len(queries):
            raise AdvisorySourceUnavailableError("OSV answer does not match the query")
        return results

    async def query(self, components: Sequence[Component]) -> dict[str, list[str]]:
        asked = [c for c in components if c.parsable]
        found: dict[str, list[str]] = {c.purl: [] for c in asked}
        for start in range(0, len(asked), self._batch_size):
            pending = asked[start : start + self._batch_size]
            tokens: list[str | None] = [None] * len(pending)
            while pending:
                results = await self._batch(
                    [_query(c, t) for c, t in zip(pending, tokens, strict=True)]
                )
                next_pending: list[Component] = []
                next_tokens: list[str | None] = []
                for component, result in zip(pending, results, strict=True):
                    for vuln in result.get("vulns", []) or []:
                        if vuln.get("id") not in found[component.purl]:
                            found[component.purl].append(str(vuln["id"]))
                    if token := result.get("next_page_token"):
                        next_pending.append(component)
                        next_tokens.append(str(token))
                pending, tokens = next_pending, next_tokens
        return found

    async def _get(self, osv_id: str) -> Advisory:
        async with self._semaphore:
            data = await self._request("GET", f"/v1/vulns/{quote(osv_id, safe='')}")
        if not isinstance(data, dict) or data.get("id") != osv_id:
            raise AdvisorySourceUnavailableError("OSV answer does not match the id")
        return advisory_from_osv(data)

    async def get_many(self, ids: Sequence[str]) -> dict[str, Advisory]:
        unique = list(dict.fromkeys(ids))
        advisories = await asyncio.gather(*(self._get(i) for i in unique))
        return dict(zip(unique, advisories, strict=True))
