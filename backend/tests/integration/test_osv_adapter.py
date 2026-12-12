"""AP-2.2: OSV adapter (FR-VI-01, FR-VI-07)."""

import json
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
import respx

from gitv.adapters.fakes.advisory_source import RecordedAdvisorySource
from gitv.adapters.osv.client import OsvAdvisorySource
from gitv.domain.dependencies.models import Ecosystem
from gitv.domain.dependencies.normalize import make_component
from gitv.ports.advisory_source import AdvisorySourceUnavailableError

OSV = Path(__file__).parents[1] / "fixtures" / "osv"
LODASH = make_component(Ecosystem.NPM, "lodash", "4.17.20")
LEFTPAD = make_component(Ecosystem.NPM, "left-pad", "1.0.0")
BATCH = "https://api.osv.dev/v1/querybatch"
SLEEPS: list[float] = []


async def no_sleep(seconds: float) -> None:
    SLEEPS.append(seconds)


@pytest.fixture
async def source() -> AsyncIterator[OsvAdvisorySource]:
    SLEEPS.clear()
    async with OsvAdvisorySource.create_client() as client:
        yield OsvAdvisorySource(client, batch_size=2, sleep=no_sleep)


def vulns(*ids: str) -> dict[str, list[dict[str, str]]]:
    return {"vulns": [{"id": i, "modified": "2026-01-01T00:00:00Z"} for i in ids]}


@respx.mock
async def test_fr_vi_01_batches_and_ids(
    respx_mock: respx.Router, source: OsvAdvisorySource
) -> None:
    unparsable = make_component(Ecosystem.NPM, "x", "github:a/b")
    third = make_component(Ecosystem.PYPI, "urllib3", "1.26.18")
    route = respx_mock.post(BATCH).mock(
        side_effect=[
            httpx.Response(200, json={"results": [vulns("GHSA-1"), {}]}),
            httpx.Response(200, json={"results": [vulns("PYSEC-1")]}),
        ]
    )
    result = await source.query([LODASH, LEFTPAD, unparsable, third])
    assert result == {LODASH.purl: ["GHSA-1"], LEFTPAD.purl: [], third.purl: ["PYSEC-1"]}
    first = json.loads(route.calls[0].request.content)
    assert first["queries"][0] == {
        "package": {"ecosystem": "npm", "name": "lodash"},
        "version": "4.17.20",
    }
    assert route.call_count == 2  # batch size 2, unparsable version not asked


@respx.mock
async def test_fr_vi_01_follows_page_token_only_for_that_query(
    respx_mock: respx.Router, source: OsvAdvisorySource
) -> None:
    route = respx_mock.post(BATCH).mock(
        side_effect=[
            httpx.Response(
                200, json={"results": [{**vulns("GHSA-1"), "next_page_token": "t1"}, {}]}
            ),
            httpx.Response(200, json={"results": [vulns("GHSA-2")]}),
        ]
    )
    result = await source.query([LODASH, LEFTPAD])
    assert result[LODASH.purl] == ["GHSA-1", "GHSA-2"]
    second = json.loads(route.calls[1].request.content)["queries"]
    assert len(second) == 1 and second[0]["page_token"] == "t1"


@respx.mock
async def test_fr_vi_07_retries_429_then_success(
    respx_mock: respx.Router, source: OsvAdvisorySource
) -> None:
    respx_mock.post(BATCH).mock(
        side_effect=[httpx.Response(429), httpx.Response(200, json={"results": [{}]})]
    )
    assert await source.query([LODASH]) == {LODASH.purl: []}
    assert SLEEPS == [0.5]


@respx.mock
async def test_fr_vi_07_three_500_raise(
    respx_mock: respx.Router, source: OsvAdvisorySource
) -> None:
    route = respx_mock.post(BATCH).mock(return_value=httpx.Response(500))
    with pytest.raises(AdvisorySourceUnavailableError) as info:
        await source.query([LODASH])
    assert route.call_count == 3
    assert SLEEPS == [0.5, 1.0]
    assert info.value.code == "advisory_source_unavailable"


@respx.mock
async def test_fr_vi_07_timeout_raises(respx_mock: respx.Router, source: OsvAdvisorySource) -> None:
    respx_mock.post(BATCH).mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(AdvisorySourceUnavailableError):
        await source.query([LODASH])


@respx.mock
async def test_fr_vi_07_empty_answer_is_never_no_findings(
    respx_mock: respx.Router, source: OsvAdvisorySource
) -> None:
    respx_mock.post(BATCH).mock(return_value=httpx.Response(200, json={}))
    with pytest.raises(AdvisorySourceUnavailableError):
        await source.query([LODASH])


@respx.mock
async def test_details_are_loaded_once_per_id(
    respx_mock: respx.Router, source: OsvAdvisorySource
) -> None:
    body = (OSV / "vulns" / "GHSA-35jh-r3h4-6jhm.json").read_text(encoding="utf-8")
    route = respx_mock.get("https://api.osv.dev/v1/vulns/GHSA-35jh-r3h4-6jhm").mock(
        return_value=httpx.Response(200, text=body)
    )
    result = await source.get_many(["GHSA-35jh-r3h4-6jhm", "GHSA-35jh-r3h4-6jhm"])
    assert result["GHSA-35jh-r3h4-6jhm"].aliases == ("CVE-2021-23337",)
    assert route.call_count == 1


@respx.mock
async def test_detail_with_other_id_is_refused(
    respx_mock: respx.Router, source: OsvAdvisorySource
) -> None:
    respx_mock.get("https://api.osv.dev/v1/vulns/GHSA-1").mock(
        return_value=httpx.Response(200, json={"id": "GHSA-2"})
    )
    with pytest.raises(AdvisorySourceUnavailableError):
        await source.get_many(["GHSA-1"])


async def test_recorded_source_answers_demo_queries() -> None:
    source = RecordedAdvisorySource(OSV)
    result = await source.query([LODASH])
    assert len(result[LODASH.purl]) == 4
