from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import models
from app.config import settings
from app.engines.claims import ClaimInput, SourceCorpusItem, verify_claim
from app.engines.complaints import parse_reviews_file, summarize_complaint_patterns, tag_review_rules
from app.engines.conditions import detect_purchase_conditions
from app.engines.conflicts import build_spec_observation
from app.engines.extraction import extract_and_validate_source
from app.engines.ledger import diff_snapshots
from app.main import create_app
from app.services.pipeline import run_analysis_pipeline

FIXTURES = Path(__file__).parent / "fixtures"


def test_pass3_conditions_negation_not_flagged_as_fee():
    """'No restocking fee' and 'Free installation' must NOT be falsely flagged as extra_charge."""
    raw = (FIXTURES / "synthetic_novabook_seller_adversarial.txt").read_text(encoding="utf-8")
    conds, _dropped = detect_purchase_conditions(raw, prefer_gemini=False)
    extra_clauses = [c.clause_text.lower() for c in conds if c.category == "extra_charge"]
    assert not any("no restocking fee" in t for t in extra_clauses), f"False positive on negated fee: {extra_clauses}"
    assert not any("free installation" in t for t in extra_clauses), f"False positive on free install: {extra_clauses}"
    assert any("handling fee" in t for t in extra_clauses), f"Missed real handling fee: {extra_clauses}"
    assert any(c.category == "non_returnable" for c in conds), "Missed non-returnable clause"


def test_pass3_complaints_dedup_and_negation():
    """Negated 'no overheating' must NOT count as overheating; duplicates must be counted once."""
    data = (FIXTURES / "synthetic_reviews_traps.csv").read_bytes()
    parsed = parse_reviews_file("synthetic_reviews_traps.csv", data)
    # 8 rows in CSV, 2 exact/whitespace duplicates of S-03 -> 6 unique reviews
    assert len(parsed) == 6, f"Expected deduplicated 6 unique reviews, got {len(parsed)}"

    assert "overheating" not in tag_review_rules("No overheating issues at all even during gaming.")
    assert "overheating" not in tag_review_rules("Never experienced overheating or fan noise.")
    assert "battery" in tag_review_rules("Battery drains very fast during calls.")


def test_pass3_ledger_ignores_whitespace_formatting_only_edits():
    """Whitespace-only formatting changes must NOT trigger a 'changed' ledger diff."""
    s1 = {
        "identity_fingerprint": "NOVACORP|NB14-2026",
        "specs_json": {
            "warranty": {"label": "Warranty", "value": "1  year   limited", "raw_value": "1  year   limited", "snippet": "Warranty: 1 year"}
        },
        "claims_json": [],
    }
    s2 = {
        "identity_fingerprint": "NOVACORP|NB14-2026",
        "specs_json": {
            "warranty": {"label": "Warranty", "value": "1 year\nlimited", "raw_value": "1 year\nlimited", "snippet": "Warranty: 1 year"}
        },
        "claims_json": [],
    }
    assert diff_snapshots(s1, s2) == [], f"Whitespace-only edit produced false diff: {diff_snapshots(s1, s2)}"


def test_pass3_claims_unit_trap_wh_vs_hours_stays_unverified():
    """56 Wh battery spec vs '20-hour battery' claim are non-comparable units -> MUST stay Unverified."""
    corpus = [
        SourceCorpusItem(
            source_id=1,
            source_title="SYNTHETIC Mfg",
            reliability_category="Manufacturer",
            raw_text="Battery: 56 Wh lithium-polymer",
        )
    ]
    obs = [build_spec_observation(1, "SYNTHETIC Mfg", "Manufacturer", "battery", "56 Wh", "NB14", 1)]
    out = verify_claim(
        ClaimInput(1, 2, "Seller", "Up to 20-hour battery life.", "performance", "Up to 20-hour battery life."),
        obs,
        corpus,
        prefer_gemini=False,
    )
    assert out.status == "Unverified", f"Expected Unverified for Wh vs hours trap, got {out.status}"


@pytest.mark.parametrize("exc", [TimeoutError("timeout"), RuntimeError("429 RESOURCE_EXHAUSTED"), ValueError("bad json")])
def test_pass4_ai_fallback_handles_errors_without_crashing(monkeypatch, exc):
    """Gemini timeouts, quota errors, and malformed JSON must fall back gracefully to local_demo."""
    from app.engines import extraction as ext_mod

    monkeypatch.setattr(ext_mod.settings, "gemini_api_key", "sk-secret-do-not-leak")

    def _boom(_raw):
        raise exc

    monkeypatch.setattr(ext_mod, "_extract_with_gemini", _boom)
    res = extract_and_validate_source("RAM: 16 GB\nStorage: 512 GB", prefer_gemini=True)
    assert res.mode_used == "local_demo"
    assert res.fallback_reason is not None
    assert "sk-secret-do-not-leak" not in res.fallback_reason
    assert any(s.field_key == "ram" for s in res.specs)


def test_pass4_api_key_never_leaks_in_health_or_settings(tmp_path: Path, monkeypatch):
    from app import database as db_mod
    from app.services import pipeline as pipe_mod

    test_db = tmp_path / "leak.db"
    eng = db_mod._make_engine(f"sqlite:///{test_db.as_posix()}")
    Sess = db_mod.sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    monkeypatch.setattr(db_mod, "engine", eng)
    monkeypatch.setattr(db_mod, "SessionLocal", Sess)
    monkeypatch.setattr(pipe_mod, "SessionLocal", Sess)
    monkeypatch.setattr(settings, "gemini_api_key", "TOP_SECRET_GEMINI_KEY_12345")
    db_mod.init_db(eng, Sess)

    with TestClient(create_app()) as c:
        for path in ("/api/health", "/api/settings"):
            r = c.get(path)
            assert r.status_code == 200
            assert "TOP_SECRET_GEMINI_KEY_12345" not in r.text


@pytest.mark.parametrize(
    "step_to_fail",
    ["product_identity", "evidence_verification", "purchase_conditions", "certifications"],
)
def test_pass3_orchestrator_each_step_degrades_gracefully(tmp_path: Path, monkeypatch, step_to_fail: str):
    from app import database as db_mod
    from app.services import pipeline as pipe_mod

    test_db = tmp_path / f"orch_{step_to_fail}.db"
    eng = db_mod._make_engine(f"sqlite:///{test_db.as_posix()}")
    Sess = db_mod.sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    monkeypatch.setattr(db_mod, "engine", eng)
    monkeypatch.setattr(db_mod, "SessionLocal", Sess)
    monkeypatch.setattr(pipe_mod, "SessionLocal", Sess)
    monkeypatch.setattr(settings, "gemini_api_key", "")
    db_mod.init_db(eng, Sess)

    with TestClient(create_app()) as c:
        tok = c.post("/api/auth/demo").json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}
        loaded = c.post("/api/samples/load", headers=hdr).json()
        aid = next(x for x in loaded if "Aero 14" in x["product_name"])["id"]

        run_analysis_pipeline(aid, is_rerun=True, injected_step_failure=step_to_fail)
        det = c.get(f"/api/history/{aid}", headers=hdr).json()
        assert det["status"] == "complete"
        steps = c.get(f"/api/analyses/{aid}/steps", headers=hdr).json()["steps"]
        expected_name = "certification_check" if step_to_fail == "certifications" else step_to_fail
        target_step = next(s for s in steps if s["step_name"] == expected_name)
        assert target_step["status"] == "failed"
        lim = c.get(f"/api/analyses/{aid}/limitations", headers=hdr).json()
        assert any(expected_name in l for l in lim["limitations"])
