from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import auth, models
from app.config import settings
from app.engines.certifications import (
    BISPublicPortalUnavailableAdapter,
    extract_certifications_from_text,
    match_manual_certification_record,
)
from app.engines.complaints import parse_reviews_file, summarize_complaint_patterns, tag_reviews_batch
from app.engines.conditions import ProposedCondition, validate_proposed_conditions
from app.engines.identity import evaluate_source_identity, extract_source_identity
from app.engines.ledger import diff_snapshots
from app.main import create_app
from app.services.pipeline import run_analysis_pipeline
from app.services.sample_generator import ensure_sample_files


@pytest.fixture(autouse=True)
def _local_demo(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")


@pytest.fixture()
def v2_env(tmp_path: Path, monkeypatch):
    test_db = tmp_path / "test_v2.db"
    from app import database as db_mod
    from app.services import pipeline as pipe_mod

    test_engine = db_mod._make_engine(f"sqlite:///{test_db.as_posix()}")
    TestSession = db_mod.sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)

    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(pipe_mod, "SessionLocal", TestSession)

    db_mod.init_db(test_engine, TestSession)
    app = create_app()
    with TestClient(app) as c:
        yield c, TestSession


def _auth_header(client: TestClient, email: str, password: str, name: str = "User") -> dict[str, str]:
    r = client.post("/api/auth/register", json={"email": email, "password": password, "full_name": name})
    if r.status_code == 409:
        r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code in (200, 201), r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_platform_auth_required_and_ownership_isolation(v2_env):
    client, _Sess = v2_env

    # Unauthenticated calls to protected routes return 401
    assert client.get("/api/history").status_code == 401
    assert client.get("/api/vault").status_code == 401

    hdr_a = _auth_header(client, "alice@example.com", "password123", "Alice")
    hdr_b = _auth_header(client, "bob@example.com", "password456", "Bob")

    # Alice uploads a vault invoice
    v_up = client.post(
        "/api/vault",
        headers=hdr_a,
        data={"title": "Alice Invoice", "item_type": "invoice"},
        files={"file": ("invoice.txt", b"Invoice #101 - Aero 14", "text/plain")},
    )
    assert v_up.status_code == 201
    vid = v_up.json()["id"]
    assert len(v_up.json()["sha256_hash"]) == 64

    # Alice can download it; Bob gets 404 on list/download/delete
    assert client.get(f"/api/vault/{vid}/download", headers=hdr_a).status_code == 200
    assert client.get(f"/api/vault/{vid}/download", headers=hdr_b).status_code == 404
    assert client.delete(f"/api/vault/{vid}", headers=hdr_b).status_code == 404
    assert client.get("/api/vault", headers=hdr_b).json()["total"] == 0


def test_phase1_identity_excludes_regional_variant_and_ledger_diffs():
    target_txt = "Brand: AeroTech\nModel Number: AX14-2025\nRAM: 16 GB\nStorage: 512 GB"
    eu_txt = "Brand: AeroTech\nModel Number: AX14-2025-EU\nSKU: AX14-2025-EU\nRegion: EU\nRAM: 32 GB"
    t_ext = extract_source_identity(target_txt)
    e_ext = extract_source_identity(eu_txt)
    res = evaluate_source_identity("AeroTech", "AX14-2025", t_ext, e_ext)
    assert res.status == "VARIANT_MISMATCH"
    assert res.excluded_from_conflicts is True

    # Ledger: changed warranty yields exactly 1 changed entry with both quotes
    s1 = {
        "identity_fingerprint": "AEROTECH|AX14-2025",
        "specs_json": {"warranty": {"label": "Warranty", "value": "12 months", "raw_value": "1 year", "snippet": "Warranty: 1 year limited"}},
        "claims_json": [],
    }
    s2 = {
        "identity_fingerprint": "AEROTECH|AX14-2025",
        "specs_json": {"warranty": {"label": "Warranty", "value": "24 months", "raw_value": "2 years", "snippet": "Warranty: 2 years limited"}},
        "claims_json": [],
    }
    changes = diff_snapshots(s1, s2)
    assert len(changes) == 1
    assert changes[0]["change_type"] == "changed"
    assert changes[0]["old_evidence"] == "Warranty: 1 year limited"
    assert changes[0]["new_evidence"] == "Warranty: 2 years limited"

    # Unchanged rescan yields 0 changes
    assert diff_snapshots(s1, s1) == []

    # Different identity yields VARIANT_DIFFERENCE
    s_var = {
        "identity_fingerprint": "AEROTECH|AX14-2025-EU",
        "specs_json": {"warranty": {"label": "Warranty", "value": "24 months", "raw_value": "2 years", "snippet": "Warranty: 2 years"}},
        "claims_json": [],
    }
    vdiff = diff_snapshots(s1, s_var)
    assert len(vdiff) == 1
    assert vdiff[0]["change_type"] == "VARIANT_DIFFERENCE"


def test_phase2_conditions_rejects_fabricated_quote():
    raw = "Returns opened after delivery are subject to a 15% restocking fee.\nSoftware licenses are non-returnable items."
    proposed = [
        ProposedCondition(
            category="extra_charge",
            clause_text="Returns opened after delivery are subject to a 15% restocking fee.",
            plain_explanation="Condition to be aware of: restocking fee applies.",
        ),
        ProposedCondition(
            category="non_returnable",
            clause_text="FABRICATED CLAUSE THAT IS NOT IN THE SOURCE TEXT",
            plain_explanation="Should be rejected.",
        ),
    ]
    valid, dropped = validate_proposed_conditions(raw, proposed)
    assert len(valid) == 1
    assert dropped == 1
    assert "unfair" not in valid[0].plain_explanation.lower()


def test_phase3_certifications_honest_unavailable_and_manual_match():
    adapter = BISPublicPortalUnavailableAdapter()
    unv = adapter.verify("BIS_CRS", "R-41098234")
    assert unv.status == "UNABLE_TO_VERIFY"
    assert "uncertified" not in unv.reason.lower()

    extracted = extract_certifications_from_text("BIS CRS Registration: R-41098234\nBIS ISI Licence: CM/L-8472910")
    schemes = {e.scheme for e in extracted}
    assert {"BIS_CRS", "BIS_ISI"}.issubset(schemes)

    # Mismatch manufacturer
    mm = match_manual_certification_record(
        expected_scheme="BIS_CRS",
        expected_number="R-41098234",
        expected_brand="AeroTech",
        expected_model="AX14-2025",
        record={
            "cert_number": "R-41098234",
            "manufacturer": "Completely Different Corp",
            "brand": "OtherBrand",
            "model": "AX14-2025",
        },
    )
    assert mm.status == "MISMATCH"

    # Verified match
    ok = match_manual_certification_record(
        expected_scheme="BIS_CRS",
        expected_number="R-41098234",
        expected_brand="AeroTech",
        expected_model="AX14-2025",
        record={
            "cert_number": "R-41098234",
            "manufacturer": "AeroTech Global",
            "brand": "AeroTech",
            "model": "AX14-2025",
            "expiry_date": "2028-10-15",
        },
        reference_date=date(2026, 12, 19),
    )
    assert ok.status == "VERIFIED"

    # Expired only when record explicitly states past expiry date
    exp = match_manual_certification_record(
        expected_scheme="BIS_CRS",
        expected_number="R-41098234",
        expected_brand="AeroTech",
        expected_model="AX14-2025",
        record={
            "cert_number": "R-41098234",
            "brand": "AeroTech",
            "model": "AX14-2025",
            "expiry_date": "2024-01-01",
        },
        reference_date=date(2026, 12, 19),
    )
    assert exp.status == "EXPIRED"


def test_phase4_complaints_threshold_and_grouping():
    # Insufficient data (< 5)
    few = [
        {"review_ref": "1", "review_date": "2026-10-01", "rating": 2, "excerpt": "Battery drains fast.", "categories": ["battery"]},
        {"review_ref": "2", "review_date": "2026-10-02", "rating": 3, "excerpt": "Runs hot.", "categories": ["overheating"]},
    ]
    res_few = summarize_complaint_patterns(few, [], [], min_review_count=5)
    assert res_few["insufficient_data"] is True

    # Real sample CSV (>= 30 reviews)
    sample_dir = ensure_sample_files()
    parsed = parse_reviews_file("aero_14_reviews.csv", (sample_dir / "aero_14_reviews.csv").read_bytes())
    assert len(parsed) >= 30
    tags = tag_reviews_batch(parsed, prefer_gemini=False)
    items = [
        {"review_ref": r.review_ref, "review_date": r.review_date, "rating": r.rating, "excerpt": r.review_text[:180], "categories": tags[r.review_ref]}
        for r in parsed
    ]
    grouped = summarize_complaint_patterns(items, [], [{"claim_text": "20-hour battery", "status": "Contradicted"}], min_review_count=5)
    assert grouped["insufficient_data"] is False
    assert grouped["label"] == "customer-reported"
    cat_map = {c["category"]: c["count"] for c in grouped["category_counts"]}
    assert cat_map["battery"] >= 8
    assert cat_map["overheating"] >= 5


def test_full_v2_sample_endpoints_and_orchestrator_degradation(v2_env):
    client, SessionCls = v2_env
    tok = client.post("/api/auth/demo").json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    # Load full sample dataset (Aero 14 + variant + policy + v2 snapshot + 36 reviews + Zenith Pro 15)
    loaded = client.post("/api/samples/load", headers=hdr)
    assert loaded.status_code == 200, loaded.text
    aero = next(x for x in loaded.json() if "Aero 14" in x["product_name"])
    aid = aero["id"]
    pid = aero["product_id"]

    # Identity endpoint: EU regional variant flagged VARIANT_MISMATCH & excluded from conflicts
    ident = client.get(f"/api/analyses/{aid}/identity", headers=hdr).json()
    statuses = {c["source_title"]: c for c in ident["checks"]}
    eu_check = statuses["aero_14_D_eu_regional_variant.txt"]
    assert eu_check["status"] == "VARIANT_MISMATCH"
    assert eu_check["excluded_from_conflicts"] is True

    # Verify Aero's RAM conflict is still 16 GB vs 8 GB (NOT polluted by EU variant's 32 GB!)
    ram_vr = next(v for v in aero["verification_results"] if v["field_key"] == "ram")
    assert ram_vr["status"] == "CONFLICTING"
    obs_vals = {o["normalized_value"] for o in ram_vr["details_json"]["observations"]}
    assert "32 GB" not in obs_vals

    # Ledger snapshots & diff: Aero 14 has 2 snapshots (warranty changed 12m -> 24m)
    snaps = client.get(f"/api/products/{pid}/snapshots", headers=hdr).json()
    assert snaps["total"] >= 2
    s_new, s_old = snaps["items"][0], snaps["items"][1]
    diff = client.get(f"/api/products/{pid}/snapshots/diff?from={s_old['id']}&to={s_new['id']}", headers=hdr).json()
    warr_changes = [c for c in diff["changes"] if c["key"] == "warranty"]
    assert len(warr_changes) == 1
    assert warr_changes[0]["change_type"] == "changed"

    # Conditions endpoint: finds restocking fee & non-returnable clause
    conds = client.get(f"/api/analyses/{aid}/conditions", headers=hdr).json()
    cats = {c["category"] for c in conds["conditions"]}
    assert "extra_charge" in cats
    assert "non_returnable" in cats

    # Network endpoint: matches stored DB rows
    net = client.get(f"/api/analyses/{aid}/network", headers=hdr).json()
    assert net["counts"]["claims"] == len(aero["claims"])
    assert len(net["nodes"]) > 0

    # Limitations endpoint
    lim = client.get(f"/api/analyses/{aid}/limitations", headers=hdr).json()
    assert lim["counts"]["excluded_variant_sources_count"] == 1

    # Certifications endpoint: finds BIS CRS R-41098234 as UNABLE_TO_VERIFY, then manual match verifies it
    certs = client.get(f"/api/analyses/{aid}/certifications", headers=hdr).json()
    crs = next(c for c in certs["items"] if c["scheme"] == "BIS_CRS")
    assert crs["status"] == "UNABLE_TO_VERIFY"
    m_resp = client.post(
        f"/api/certifications/{crs['id']}/manual-record",
        headers=hdr,
        json={"cert_number": "R-41098234", "brand": "AeroTech", "model": "AX14-2025", "expiry_date": "2028-10-15"},
    )
    assert m_resp.status_code == 200
    assert m_resp.json()["status"] == "VERIFIED"

    # Complaints endpoint: seeded 36 reviews grouped
    comp = client.get(f"/api/analyses/{aid}/complaints", headers=hdr).json()
    assert comp["insufficient_data"] is False
    assert comp["total_reviews"] >= 30

    # Orchestrator steps + provenance IDs resolve to real Evidence rows
    steps = client.get(f"/api/analyses/{aid}/steps", headers=hdr).json()["steps"]
    assert len(steps) >= 5
    with SessionCls() as db:
        for st in steps:
            for eid in st["provenance_evidence_ids"]:
                assert db.get(models.Evidence, eid) is not None

    # Graceful degradation: simulate killing `purchase_conditions` step
    run_analysis_pipeline(aid, is_rerun=True, injected_step_failure="purchase_conditions")
    steps_after = client.get(f"/api/analyses/{aid}/steps", headers=hdr).json()["steps"]
    pc_step = next(s for s in steps_after if s["step_name"] == "purchase_conditions")
    assert pc_step["status"] == "failed"
    det_after = client.get(f"/api/history/{aid}", headers=hdr).json()
    assert det_after["status"] == "complete"
    lim_after = client.get(f"/api/analyses/{aid}/limitations", headers=hdr).json()
    assert any("purchase_conditions" in l for l in lim_after["limitations"])
