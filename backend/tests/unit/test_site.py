"""Project page rules (AP-7.5, SEC-12, R-13): no scripts, headers set, legal pages linked."""

import json
import re
from pathlib import Path

import pytest

SITE = Path(__file__).parents[3] / "site"
PAGES = sorted(p.name for p in SITE.glob("*.html"))


@pytest.mark.parametrize("page", PAGES)
def test_pages_load_nothing_from_third_parties_and_run_no_script(page: str) -> None:
    html = (SITE / page).read_text(encoding="utf-8")
    assert "<script" not in html.lower()
    for src in re.findall(r'(?:src|href)="([^"]+)"', html):
        if 'rel="stylesheet"' in html and src.endswith(".css"):
            assert src.startswith("/"), f"{page}: stylesheet from {src}"
    assert re.search(r'<html lang="(en|de)">', html)


def test_start_page_links_demo_and_legal_pages() -> None:
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert "https://gitv-platform.onrender.com" in html
    assert "up to a minute" in html  # cold start hint (R-09)
    assert 'href="/impressum.html"' in html and 'href="/datenschutz.html"' in html


def test_headers_file_sets_the_security_headers() -> None:
    text = (SITE / "_headers").read_text(encoding="utf-8")
    for header in (
        "Content-Security-Policy: default-src 'none'",
        "frame-ancestors 'none'",
        "Strict-Transport-Security: max-age=31536000",
        "X-Content-Type-Options: nosniff",
        "Referrer-Policy: no-referrer",
    ):
        assert header in text


def test_example_report_is_a_current_scan_report() -> None:
    report = json.loads((SITE / "example-report.json").read_text(encoding="utf-8"))
    assert report["report"] == "scan" and report["schema_version"] == 1
    assert report["package_count"] == 52 and len(report["findings"]) == 20
