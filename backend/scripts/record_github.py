"""Record real GitHub answers for tests (no token, public repositories only).

Run: uv run python scripts/record_github.py  -> tests/fixtures/github/*.json
Only selected response headers are kept; request headers are not stored.
"""

import json
from pathlib import Path

import httpx

OUT = Path(__file__).parents[1] / "tests" / "fixtures" / "github"
KEEP = ("content-type", "x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-reset")
HEADERS = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
CALLS = {
    "repo_ok": "/repos/octocat/Hello-World",
    "repo_not_found": "/repos/octocat/gitv-does-not-exist",
    "branch_ok": "/repos/octocat/Hello-World/branches/master",
}


def save(name: str, url: str, response: httpx.Response) -> None:
    record = {
        "request": {"method": "GET", "url": url},
        "response": {
            "status": response.status_code,
            "headers": {k: v for k, v in response.headers.items() if k.lower() in KEEP},
            "body": response.text,
        },
    }
    (OUT / f"{name}.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with httpx.Client(base_url="https://api.github.com", headers=HEADERS, timeout=10) as client:
        for name, path in CALLS.items():
            save(name, f"https://api.github.com{path}", client.get(path))
        sha = json.loads((OUT / "branch_ok.json").read_text())["response"]["body"]
        sha = json.loads(sha)["commit"]["sha"]
        tree = f"/repos/octocat/Hello-World/git/trees/{sha}"
        save(
            "tree_ok",
            f"https://api.github.com{tree}?recursive=1",
            client.get(tree, params={"recursive": "1"}),
        )
        readme = "/repos/octocat/Hello-World/contents/README"
        response = client.get(
            readme, params={"ref": sha}, headers={"Accept": "application/vnd.github.raw+json"}
        )
        save("file_ok", f"https://api.github.com{readme}?ref={sha}", response)


if __name__ == "__main__":
    main()
