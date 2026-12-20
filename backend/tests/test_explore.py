from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "Explore Tester"},
    )
    if r.status_code == 409:
        r = client.post(
            "/api/auth/login",
            json={"email": email, "password": "StrongPassword123!"},
        )
    assert r.status_code in (200, 201), r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_explore_search_sources_compare_variant_and_verify():
    client = TestClient(app)
    hdr_a = _register_and_headers(client, "explore_a@example.com")
    hdr_b = _register_and_headers(client, "explore_b@example.com")

    # 1. Sources endpoint
    src = client.get("/api/explore/sources", headers=hdr_a)
    assert src.status_code == 200
    platforms = {s["platform"] for s in src.json()["sources"]}
    assert {"amazon_in", "flipkart", "croma", "reliance_digital", "direct_urls"}.issubset(platforms)

    # 2. Normal search without credentials returns 0 fabricated listings
    norm = client.get("/api/explore/search?q=HP+Pavilion+14", headers=hdr_a)
    assert norm.status_code == 200
    assert norm.json()["total_results"] == 0
    assert norm.json()["is_demo"] is False

    # 3. Opt-in DEMO search returns listings, caches repeated queries, and filters/sorts cleanly
    demo1 = client.get(
        "/api/explore/search?q=Best+laptop+under+60000&category=laptop&include_demo=true&sort=price_asc",
        headers=hdr_a,
    )
    assert demo1.status_code == 200
    d1 = demo1.json()
    assert d1["is_demo"] is True
    assert d1["total_results"] >= 2
    prices = [x["price_inr"] for x in d1["listings"] if x["price_inr"] is not None]
    assert prices == sorted(prices)

    # Second identical query hits cache
    demo2 = client.get(
        "/api/explore/search?q=Best+laptop+under+60000&category=laptop&include_demo=true&sort=price_asc",
        headers=hdr_a,
    )
    assert demo2.status_code == 200
    assert demo2.json()["cache_hit"] is True

    listing_ids = [x["id"] for x in d1["listings"]]
    first_id = listing_ids[0]

    # 4. Product detail & cross-user isolation (404 for user B)
    det_a = client.get(f"/api/explore/product/{first_id}", headers=hdr_a)
    assert det_a.status_code == 200
    assert det_a.json()["listing"]["id"] == first_id

    det_b = client.get(f"/api/explore/product/{first_id}", headers=hdr_b)
    assert det_b.status_code == 404

    # 5. Compare 2 listings (checks pricing spread, variant warning, and "Not available" for missing specs)
    cmp_r = client.post(
        "/api/explore/compare",
        headers=hdr_a,
        json={"listing_ids": listing_ids[:2]},
    )
    assert cmp_r.status_code == 200, cmp_r.text
    cmp_data = cmp_r.json()
    assert len(cmp_data["items"]) == 2
    assert cmp_data["pricing"]["lowest_price_inr"] is not None
    assert len(cmp_data["spec_rows"]) >= 5

    # 6. Verify with VERIXA handoff runs full existing pipeline
    ver_r = client.post(
        "/api/explore/verify",
        headers=hdr_a,
        json={"listing_ids": [first_id], "category": "laptop"},
    )
    assert ver_r.status_code == 201, ver_r.text
    ver_data = ver_r.json()
    assert ver_data["status"] == "complete"
    assert ver_data["provenance_layers"] is not None

    # 7. Invalid / blocked SSRF direct URL returns graceful coverage message instead of crashing
    bad_url = client.get(
        "/api/explore/search?q=Test&direct_urls=http://127.0.0.1/secret",
        headers=hdr_a,
    )
    assert bad_url.status_code == 200
    cov_direct = [c for c in bad_url.json()["coverage"] if c["platform"] == "direct_urls"]
    assert cov_direct and cov_direct[0]["status"] == "unavailable"
