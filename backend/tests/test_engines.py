from __future__ import annotations

from datetime import date

from app.engines.claims import ClaimInput, SourceCorpusItem, verify_claim
from app.engines.conflicts import build_spec_observation, detect_conflicts
from app.engines.evidence_guard import verify_verbatim_snippet
from app.engines.explanation import build_rule_based_explanation
from app.engines.extraction import extract_and_validate_source, extract_with_rules
from app.engines.freshness import evaluate_freshness
from app.engines.missing_info import evaluate_missing_info
from app.engines.normalization import normalize_field_value, values_match
from app.engines.reliability import classify_source_reliability


def test_evidence_guard_accepts_verbatim_and_rejects_fabricated():
    raw = "RAM: 16 GB LPDDR5\nStorage: 512 GB NVMe SSD"
    pages = [{"page": 1, "text": raw}]
    ok, canon, page = verify_verbatim_snippet(raw, "RAM: 16 GB LPDDR5", pages)
    assert ok is True
    assert canon == "RAM: 16 GB LPDDR5"
    assert page == 1

    ok2, _, _ = verify_verbatim_snippet(raw, "RAM: 32 GB DDR5", pages)
    assert ok2 is False


def test_extraction_drops_ungrounded_snippets_from_model(monkeypatch):
    from app.engines import extraction as ext_mod
    from app.engines.extraction import ExtractedField, SourceExtractionSchema

    monkeypatch.setattr(ext_mod.settings, "gemini_api_key", "fake-test-key")
    monkeypatch.setattr(
        ext_mod,
        "_extract_with_gemini",
        lambda _raw: SourceExtractionSchema(
            specs=[
                ExtractedField(field_key="ram", value="16 GB", snippet="RAM: 16 GB LPDDR5"),
                ExtractedField(field_key="battery", value="20 hours", snippet="HALLUCINATED SNIPPET"),
            ]
        ),
    )
    res = ext_mod.extract_and_validate_source("RAM: 16 GB LPDDR5\nStorage: 512 GB SSD", prefer_gemini=True)
    assert len(res.specs) == 1
    assert res.specs[0].field_key == "ram"
    assert res.dropped_count == 1


def test_normalization_units():
    assert normalize_field_value("storage", "1 TB NVMe SSD").normalized == "1024 GB"
    assert normalize_field_value("storage", "1024 GB SSD").normalized == "1024 GB"
    assert values_match(
        "storage",
        normalize_field_value("storage", "1 TB"),
        normalize_field_value("storage", "1024 GB"),
    )

    assert normalize_field_value("warranty", "1 year limited").normalized == "12 months"
    assert normalize_field_value("warranty", "24 months").normalized == "24 months"
    assert values_match(
        "warranty",
        normalize_field_value("warranty", "2 years"),
        normalize_field_value("warranty", "24 months"),
    )

    p1 = normalize_field_value("price", "$1,199")
    p2 = normalize_field_value("price", "USD 1199")
    p3 = normalize_field_value("price", "EUR 1199")
    assert values_match("price", p1, p2) is True
    assert values_match("price", p1, p3) is False


def test_conflicts_consistent_incomplete_and_variant_grouping():
    # Conflict: 8GB vs 12GB same model
    obs = [
        build_spec_observation(1, "Source A", "Manufacturer", "ram", "8 GB", "M100", 1),
        build_spec_observation(2, "Source B", "Seller", "ram", "12 GB", "M100", 2),
        # Consistent storage
        build_spec_observation(1, "Source A", "Manufacturer", "storage", "1 TB", "M100", 3),
        build_spec_observation(2, "Source B", "Seller", "storage", "1024 GB", "M100", 4),
        # Incomplete warranty (only in Source A)
        build_spec_observation(1, "Source A", "Manufacturer", "warranty", "1 year", "M100", 5),
    ]
    res = {r.field_key: r for r in detect_conflicts(obs, total_successful_sources=2, primary_model="M100")}
    assert res["ram"].status == "CONFLICTING"
    assert res["storage"].status == "CONSISTENT"
    assert res["warranty"].status == "INCOMPLETE"

    # Different variants must NOT be marked CONFLICTING
    var_obs = [
        build_spec_observation(1, "Base Sheet", "Manufacturer", "ram", "8 GB", "AX-BASE", 10),
        build_spec_observation(2, "Pro Sheet", "Manufacturer", "ram", "32 GB", "AX-PRO", 11),
    ]
    vres = {r.field_key: r for r in detect_conflicts(var_obs, total_successful_sources=2)}
    assert vres["ram"].status == "DIFFERENT_VARIANT"


def test_missing_info_never_contradicted():
    rep = evaluate_missing_info("laptop", {"processor", "ram", "storage", "price"})
    assert rep.completeness_pct == 50.0
    missing_keys = {m.field_key for m in rep.missing_findings}
    assert missing_keys == {"battery", "display", "os", "warranty"}
    assert all(m.status == "MISSING" for m in rep.missing_findings)


def test_claims_supported_contradicted_unverified():
    corpus = [
        SourceCorpusItem(
            source_id=1,
            source_title="Official Datasheet",
            reliability_category="Manufacturer",
            raw_text="Battery: 9 hours video playback\nCertification: IP53 splash-resistant chassis tested to IEC 60529.",
        )
    ]
    obs = [
        build_spec_observation(1, "Official Datasheet", "Manufacturer", "battery", "9 hours video playback", "AX14", 1)
    ]

    c_contra = verify_claim(
        ClaimInput(1, 2, "Seller", "Up to 20-hour battery life.", "performance", "Up to 20-hour battery life."),
        obs,
        corpus,
        prefer_gemini=False,
    )
    assert c_contra.status == "Contradicted"

    c_unv = verify_claim(
        ClaimInput(2, 2, "Seller", "Built with military-grade durability.", "safety", "Built with military-grade durability."),
        obs,
        corpus,
        prefer_gemini=False,
    )
    assert c_unv.status == "Unverified"

    c_sup = verify_claim(
        ClaimInput(3, 2, "Seller", "IP-rated splash resistant protection.", "certification", "IP-rated splash resistant protection."),
        obs,
        corpus,
        prefer_gemini=False,
    )
    assert c_sup.status == "Supported"


def test_reliability_categories():
    r_mfg = classify_source_reliability("pdf", "aero_14_A_manufacturer_sheet.pdf", "aero_14_A_manufacturer_sheet.pdf", None, "Manufacturer Specification Sheet")
    assert r_mfg.category == "Manufacturer"
    assert len(r_mfg.factors) >= 1

    r_cert = classify_source_reliability("pdf", "IEC_60529_compliance_cert.pdf", "IEC_60529_compliance_cert.pdf")
    assert r_cert.category == "Certification body"

    r_sel = classify_source_reliability("docx", "seller_brochure.docx", "seller_brochure.docx", None, "Buy Now! Limited Time Offer")
    assert r_sel.category == "Seller"

    r_usr = classify_source_reliability("manual", "Pasted listing", raw_text="Some text")
    assert r_usr.category == "User text"

    r_unk = classify_source_reliability("txt", "notes.txt", "notes.txt", None, "Plain specs without origin markers")
    assert r_unk.category == "Unknown"


def test_freshness_threshold_and_undated_never_outdated():
    ref = date(2026, 12, 19)
    assert evaluate_freshness("2026-10-15", threshold_days=365, reference_date=ref).status == "Recent"
    assert evaluate_freshness("2023-04-10", threshold_days=365, reference_date=ref).status == "Outdated"
    assert evaluate_freshness(None, threshold_days=365, reference_date=ref).status == "Unknown date"
    assert evaluate_freshness("", threshold_days=1, reference_date=ref).status == "Unknown date"
    # Threshold sensitivity
    assert evaluate_freshness("2026-10-15", threshold_days=30, reference_date=ref).status == "Outdated"


def test_rule_based_extraction_and_explanation():
    txt = "Product Name: Test Phone\nPublished Date: 2026-11-01\nRAM: 8 GB\nBattery: 12 hours"
    extracted = extract_with_rules(txt)
    assert extracted.published_date is not None
    assert extracted.published_date.iso_date == "2026-11-01"
    keys = {s.field_key for s in extracted.specs}
    assert {"name", "ram", "battery"}.issubset(keys)

    exp = build_rule_based_explanation(
        product_name="Test Phone",
        completeness_pct=50.0,
        conflicts=[{"label": "RAM"}],
        consistent=[],
        incomplete=[],
        missing_fields=[{"label": "Warranty"}],
        claims=[{"status": "Unverified"}],
        sources=[{"fetch_status": "ok", "freshness_status": "Unknown date"}],
    )
    assert "Test Phone" in exp
    assert "RAM" in exp
    assert "not treated as contradicted" in exp.lower()
