"""AP-4.5: 15 malicious URL variants never reach a host (FR-RC-01, FR-RC-02, SEC-01)."""

import pytest

from tests.api.conftest import Api

MALICIOUS = [
    "http://169.254.169.254/latest/meta-data/",
    "https://github.com@169.254.169.254/a/b",
    "https://github.com.evil.example/a/b",
    "https://evil.example/https://github.com/a/b",
    "file:///etc/passwd",
    "javascript:alert(1)",
    "https://github.com/a/b/../../../../etc/passwd",
    "https://github.com/a/b?redirect=https://evil.example",
    "https://github.com/a/b#@evil.example",
    "https://github.com/a/b\r\nHost: evil.example",
    "https://github.com:22/a/b",
    "https://localhost/a/b",
    "https://github.com/%2e%2e/b",
    "https://xn--github-xxx.com/a/b",
    "https://github.com/" + "a" * 101 + "/b",
]


@pytest.mark.parametrize("url", MALICIOUS)
async def test_malicious_url_is_rejected_without_host_contact(api: Api, url: str) -> None:
    response = await api.client.post("/api/v1/scans", json={"url": url})
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_repository_url"
    assert "evil" not in response.text and "169.254" not in response.text
    overview = await api.client.get("/api/v1/repositories/a/b")
    assert overview.status_code == 404  # nothing was resolved or stored


async def test_overlong_body_is_rejected(api: Api) -> None:
    response = await api.client.post("/api/v1/scans", json={"url": "x" * 1000})
    assert (response.status_code, response.json()["code"]) == (422, "validation_error")


async def test_unknown_api_path_is_problem_json(api: Api) -> None:
    response = await api.client.get("/api/v1/nope")
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
