from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import init_db
from app.main import create_app


@pytest.fixture(autouse=True)
def _force_local_demo(monkeypatch):
    # Ensure tests always run deterministically without requiring a Gemini key
    monkeypatch.setattr(settings, "gemini_api_key", "")


@pytest.fixture()
def client(tmp_path: Path, monkeypatch):
    # Use a fresh temporary SQLite DB per test module run
    test_db = tmp_path / "test_verixa.db"
    from app import database as db_mod
    from app.services import pipeline as pipe_mod

    test_engine = db_mod._make_engine(f"sqlite:///{test_db.as_posix()}")
    TestSession = db_mod.sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)

    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(pipe_mod, "SessionLocal", TestSession)

    from app import auth, models  # noqa: F401
    db_mod.Base.metadata.create_all(bind=test_engine)
    with TestSession() as db:
        auth.ensure_demo_user(db)
        db.add(models.AppSettings(id=1, freshness_threshold_days=365, min_review_count=5))
        db.commit()

    app = create_app()
    with TestClient(app) as c:
        # Authenticate default test client as seeded demo user
        tok = c.post("/api/auth/demo").json()["access_token"]
        c.headers.update({"Authorization": f"Bearer {tok}"})
        yield c


def test_health_and_settings(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["mode"] == "local_demo"
    assert data["database"] == "ok"

    sr = client.get("/api/settings")
    assert sr.status_code == 200
    assert sr.json()["freshness_threshold_days"] == 365

    ur = client.put("/api/settings", json={"freshness_threshold_days": 180})
    assert ur.status_code == 200
    assert ur.json()["freshness_threshold_days"] == 180


def test_seeded_demo_pipeline_assertions(client: TestClient):
    """Verify POST /api/samples/load executes the REAL pipeline and yields EVERY seeded finding."""
    r = client.post("/api/samples/load")
    assert r.status_code == 200
    loaded = r.json()
    assert len(loaded) == 2

    aero = next(item for item in loaded if "Aero 14" in item["product_name"])
    zenith = next(item for item in loaded if "Zenith Pro 15" in item["product_name"])

    assert aero["status"] == "complete"
    assert aero["is_sample"] is True
    assert aero["mode"] == "local_demo"
    assert aero["dropped_ungrounded_count"] == 0

    # --- Aero 14 spec checks ---
    aero_vrs = {vr["field_key"]: vr for vr in aero["verification_results"]}
    assert aero_vrs["ram"]["status"] == "CONFLICTING", f"Expected RAM CONFLICTING, got {aero_vrs.get('ram')}"
    assert aero_vrs["storage"]["status"] == "CONSISTENT", f"Expected storage CONSISTENT, got {aero_vrs.get('storage')}"
    assert aero_vrs["warranty"]["status"] == "INCOMPLETE", f"Expected warranty INCOMPLETE, got {aero_vrs.get('warranty')}"
    assert aero_vrs["os"]["status"] == "MISSING", f"Expected os MISSING, got {aero_vrs.get('os')}"

    # Every spec finding must carry verbatim evidence verified in source
    for sp in aero["specifications"]:
        assert sp["evidence"]["verified_in_source"] is True
        assert len(sp["evidence"]["snippet"]) >= 2

    # --- Aero 14 claims checks ---
    claims = aero["claims"]
    battery_claim = next(c for c in claims if "20-hour battery" in c["claim_text"].lower())
    assert battery_claim["status"] == "Contradicted", f"Got: {battery_claim}"
    assert len(battery_claim["contradicting_evidence"]) >= 1

    mil_claim = next(c for c in claims if "military-grade" in c["claim_text"].lower())
    assert mil_claim["status"] == "Unverified", f"Got: {mil_claim}"

    ip_claim = next(c for c in claims if "splash resistant" in c["claim_text"].lower())
    assert ip_claim["status"] == "Supported", f"Got: {ip_claim}"
    assert len(ip_claim["supporting_evidence"]) >= 1

    # --- Aero 14 freshness dates: Recent (A), Outdated (B), Unknown date (C) ---
    src_by_name = {s["filename"]: s for s in aero["sources"]}
    assert src_by_name["aero_14_A_manufacturer_sheet.pdf"]["freshness_status"] == "Recent"
    assert src_by_name["aero_14_A_manufacturer_sheet.pdf"]["reliability_category"] == "Manufacturer"
    assert src_by_name["aero_14_B_seller_brochure.docx"]["freshness_status"] == "Outdated"
    assert src_by_name["aero_14_B_seller_brochure.docx"]["reliability_category"] == "Seller"
    assert src_by_name["aero_14_C_seller_listing.txt"]["freshness_status"] == "Unknown date"

    # --- Zenith Pro 15 has zero conflicts ---
    assert zenith["status"] == "complete"
    assert zenith["conflicts_count"] == 0

    # --- Dashboard stats come strictly from SQL ---
    # Note: v2 samples/load runs 3 analyses: Aero 14 Snapshot #1, Aero 14 Snapshot #2, and Zenith Pro 15
    dash = client.get("/api/dashboard/stats")
    assert dash.status_code == 200
    ds = dash.json()
    assert ds["products_analyzed"] == 3
    assert ds["conflicts_found"] >= 1
    assert ds["supported_claims"] >= 1

    # --- Compare endpoint ---
    comp = client.post("/api/compare", json={"analysis_ids": [aero["id"], zenith["id"]]})
    assert comp.status_code == 200
    cdata = comp.json()
    assert len(cdata["products"]) == 2
    ram_row = next(row for row in cdata["rows"] if row["parameter"] == "ram")
    assert ram_row["values"][0]["value"] != ram_row["values"][1]["value"]
    os_row = next(row for row in cdata["rows"] if row["parameter"] == "os")
    assert os_row["values"][0]["value"] == "Not available"
    assert "Windows 11 Pro" in os_row["values"][1]["value"]

    # --- PDF report endpoint ---
    pdf_resp = client.get(f"/api/report/{aero['id']}")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")

    # --- History + Delete (cascade) ---
    hist = client.get("/api/history")
    assert hist.status_code == 200
    assert len(hist.json()) == 3

    del_resp = client.delete(f"/api/history/{aero['id']}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
    assert client.get(f"/api/history/{aero['id']}").status_code == 404
    assert len(client.get("/api/history").json()) == 2


def test_upload_validation_and_manual_analysis(client: TestClient):
    # Reject unsupported extension
    bad = client.post("/api/upload", files={"files": ("bad.exe", b"MZ1234", "application/octet-stream")})
    assert bad.status_code == 400

    # Accept valid TXT
    good = client.post(
        "/api/upload",
        files={"files": ("seller.txt", b"Product Name: Phone X\nRAM: 8 GB\nStorage: 256 GB", "text/plain")},
    )
    assert good.status_code == 200
    fid = good.json()["files"][0]["file_id"]

    # Start analysis combining uploaded TXT + unsafe URL (should gracefully record URL error, not crash)
    an = client.post(
        "/api/analyze",
        json={
            "product_name": "Phone X",
            "category": "smartphone",
            "uploaded_file_ids": [fid],
            "urls": ["http://127.0.0.1/blocked"],
            "manual_texts": [{"title": "Buyer note", "text": "RAM: 12 GB\nStorage: 256 GB"}],
        },
    )
    assert an.status_code == 202
    aid = an.json()["id"]

    detail = client.get(f"/api/history/{aid}").json()
    assert detail["status"] == "complete"
    failed_url_src = next(s for s in detail["sources"] if s["source_type"] == "url")
    assert failed_url_src["fetch_status"] == "failed"
    assert "blocked" in (failed_url_src["fetch_error"] or "").lower()

    vrs = {v["field_key"]: v for v in detail["verification_results"]}
    assert vrs["ram"]["status"] == "CONFLICTING"
    assert vrs["storage"]["status"] == "CONSISTENT"
