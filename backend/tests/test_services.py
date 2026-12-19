from __future__ import annotations

import httpx
import pytest

from app.services.url_fetcher import URLFetchError, UnsafeURLError, fetch_url_safely, validate_url_safety


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1:8000/secret",
        "http://localhost/admin",
        "http://10.0.0.5/internal",
        "http://192.168.1.1/router",
        "http://169.254.169.254/latest/meta-data/",
        "file:///etc/passwd",
        "ftp://example.com/file.txt",
    ],
)
def test_url_safety_blocks_private_and_non_http(bad_url: str):
    with pytest.raises(UnsafeURLError):
        validate_url_safety(bad_url)


def test_url_fetcher_enforces_size_cap():
    big_body = b"<html><body>" + (b"A" * (3 * 1024 * 1024)) + b"</body></html>"

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, content=big_body)

    transport = httpx.MockTransport(handler)
    with pytest.raises(URLFetchError, match="limit"):
        fetch_url_safely(
            "https://example.com/big",
            max_bytes=2 * 1024 * 1024,
            transport=transport,
            skip_dns_validation=True,
        )


def test_url_fetcher_extracts_html_text_and_meta():
    html = (
        "<html><head><title>Sample Product Page</title>"
        '<meta property="article:published_time" content="2026-09-10T00:00:00Z">'
        "</head><body><nav>Menu</nav><main><h1>Widget Pro</h1><p>RAM: 16 GB</p></main>"
        "<script>alert(1)</script></body></html>"
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, text=html)

    doc = fetch_url_safely(
        "https://example.com/product",
        transport=httpx.MockTransport(handler),
        skip_dns_validation=True,
    )
    assert doc.title == "Sample Product Page"
    assert "RAM: 16 GB" in doc.raw_text
    assert "alert(1)" not in doc.raw_text
    assert doc.published_date_meta == "2026-09-10T00:00:00Z"


def test_url_fetcher_reports_http_errors():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="Not found")

    with pytest.raises(URLFetchError, match="404"):
        fetch_url_safely(
            "https://example.com/missing",
            transport=httpx.MockTransport(handler),
            skip_dns_validation=True,
        )
