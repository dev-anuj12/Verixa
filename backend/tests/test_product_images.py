from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.engines.normalization import normalize_display, values_match
from app.main import create_app
from app.services.url_fetcher import fetch_url_safely


def test_url_fetcher_extracts_jsonld_og_and_twitter_images_and_blocks_logos_and_ssrf():
    html = """
    <html>
      <head>
        <title>NovaBook Pro 14 Official</title>
        <meta property="og:image" content="https://cdn.example.com/images/novabook-og.jpg" />
        <meta property="og:image" content="https://cdn.example.com/assets/site-logo.png" />
        <meta property="og:image" content="http://127.0.0.1/secret.jpg" />
        <meta name="twitter:image" content="/images/novabook-side.jpg" />
        <script type="application/ld+json">
          {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": "NovaBook Pro 14",
            "brand": {"@type": "Brand", "name": "NovaTech"},
            "sku": "NBP14-2026-US",
            "color": "Space Grey",
            "image": [
              "https://cdn.example.com/images/novabook-primary.jpg",
              "https://cdn.example.com/images/novabook-favicon.ico"
            ],
            "offers": {
              "@type": "Offer",
              "priceCurrency": "USD",
              "price": "1299"
            }
          }
        </script>
      </head>
      <body>
        <main><h1>NovaBook Pro 14</h1><p>RAM: 16 GB LPDDR5</p></main>
      </body>
    </html>
    """

    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, text=html)

    doc = fetch_url_safely(
        "https://shop.example.com/products/novabook-pro-14",
        transport=httpx.MockTransport(handler),
        skip_dns_validation=True,
    )
    assert doc.primary_image_url == "https://cdn.example.com/images/novabook-primary.jpg"
    urls = [g["url"] for g in doc.gallery_images]
    assert "https://cdn.example.com/images/novabook-primary.jpg" in urls
    assert "https://cdn.example.com/images/novabook-og.jpg" in urls
    assert "https://shop.example.com/images/novabook-side.jpg" in urls
    # Blocked logo, favicon, and loopback SSRF image URL
    assert not any("site-logo" in u for u in urls)
    assert not any("favicon" in u for u in urls)
    assert not any("127.0.0.1" in u for u in urls)
    # Schema.org Product structured fields extracted into raw_text
    assert "Product Name: NovaBook Pro 14" in doc.raw_text
    assert "Brand: NovaTech" in doc.raw_text
    assert "SKU: NBP14-2026-US" in doc.raw_text
    assert "Colour: Space Grey" in doc.raw_text
    assert "Price: USD 1299" in doc.raw_text


def test_url_fetcher_handles_missing_images_gracefully():
    html = "<html><head><title>Plain Spec Page</title></head><body><p>RAM: 8 GB</p></body></html>"
    doc = fetch_url_safely(
        "https://shop.example.com/plain",
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, headers={"content-type": "text/html"}, text=html)),
        skip_dns_validation=True,
    )
    assert doc.primary_image_url is None
    assert doc.gallery_images == []


def test_hyphenated_display_normalization_bugfix():
    a = normalize_display("13.6-inch (diagonal) LED-backlit display with IPS technology")
    b = normalize_display("13.6 inch Liquid Retina display, 500 nits")
    assert a.numeric_value == 13.6
    assert b.numeric_value == 13.6
    assert values_match("display", a, b) is True


def test_user_product_image_upload_magic_bytes_and_owner_isolation(tmp_path: Path, monkeypatch):
    from app import database as db_mod
    from app.services import pipeline as pipe_mod

    test_db = tmp_path / "img_test.db"
    eng = db_mod._make_engine(f"sqlite:///{test_db.as_posix()}")
    Sess = db_mod.sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    monkeypatch.setattr(db_mod, "engine", eng)
    monkeypatch.setattr(db_mod, "SessionLocal", Sess)
    monkeypatch.setattr(pipe_mod, "SessionLocal", Sess)
    monkeypatch.setattr(settings, "gemini_api_key", "")
    db_mod.init_db(eng, Sess)

    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    with TestClient(create_app()) as c:
        tok_a = c.post("/api/auth/register", json={"email": "imga@example.com", "password": "password123", "full_name": "A"}).json()["access_token"]
        tok_b = c.post("/api/auth/register", json={"email": "imgb@example.com", "password": "password123", "full_name": "B"}).json()["access_token"]
        ha = {"Authorization": f"Bearer {tok_a}"}
        hb = {"Authorization": f"Bearer {tok_b}"}

        an = c.post(
            "/api/analyze",
            headers=ha,
            json={"product_name": "My Laptop", "category": "laptop", "manual_texts": [{"title": "Spec", "text": "RAM: 16 GB\nStorage: 512 GB"}]},
        )
        assert an.status_code == 202
        pid = an.json()["product_id"]

        # Reject fake PNG magic bytes
        bad = c.post(f"/api/products/{pid}/image", headers=ha, files={"file": ("fake.png", b"not-a-png", "image/png")})
        assert bad.status_code == 400

        # Accept valid PNG
        ok = c.post(f"/api/products/{pid}/image", headers=ha, files={"file": ("laptop.png", tiny_png, "image/png")})
        assert ok.status_code == 201
        img_url = ok.json()["primary_image_url"]
        assert img_url.startswith(f"/api/products/{pid}/image/")

        # Owner can read image with nosniff; User B gets 404
        dl_a = c.get(img_url, headers=ha)
        assert dl_a.status_code == 200
        assert dl_a.headers.get("x-content-type-options") == "nosniff"
        assert c.get(img_url, headers=hb).status_code == 404
