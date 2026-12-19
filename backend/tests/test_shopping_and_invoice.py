from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.config import settings
from app.main import create_app
from app.services.invoice_extraction_service import extract_invoice_structured
from app.services.invoice_ocr_service import redact_customer_pii
from app.services.product_matching_service import match_shopping_listings
from app.services.recommendation_service import parse_nl_shopping_query, rank_listings_transparently


@pytest.fixture()
def v3_env(tmp_path: Path, monkeypatch):
    test_db = tmp_path / "test_v3.db"
    from app import database as db_mod
    from app.services import pipeline as pipe_mod

    eng = db_mod._make_engine(f"sqlite:///{test_db.as_posix()}")
    Sess = db_mod.sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    monkeypatch.setattr(db_mod, "engine", eng)
    monkeypatch.setattr(db_mod, "SessionLocal", Sess)
    monkeypatch.setattr(pipe_mod, "SessionLocal", Sess)
    monkeypatch.setattr(settings, "gemini_api_key", "")
    db_mod.init_db(eng, Sess)

    with TestClient(create_app()) as c:
        yield c


def _make_sample_gst_invoice_pdf(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=LETTER)
    lines = [
        "SYNTHETIC TAX INVOICE (TEST FIXTURE)",
        "Seller: MegaTech Retail India Pvt Ltd",
        "GSTIN: 29ABCDE1234F1Z5",
        "Invoice No: INV-2026-8841",
        "Invoice Date: 2026-11-15",
        "Customer Name: Rahul Sharma",
        "Bill To: 42 MG Road, Bengaluru, rahul.test@example.com, +91 9876543210, ABCDE1234F",
        "1. AeroTech Aero 14 Ultrabook AX14-2025 | Qty: 1 | INR 57,990 | S/N: SN-AX14-9901 | Warranty: 1 year onsite",
        "2. NovaMouse Pro Wireless NM-200 | Qty: 2 | INR 1,499",
    ]
    y = 740
    for ln in lines:
        c.drawString(50, y, ln)
        y -= 22
    c.save()


def test_pii_redaction_strips_customer_details():
    raw = "Bill To: 12 Park Street\nEmail: user@example.com\nPhone: +91 9876543210\nPAN: ABCDE1234F\nProduct Name: Laptop"
    red = redact_customer_pii(raw)
    assert "user@example.com" not in red
    assert "9876543210" not in red
    assert "ABCDE1234F" not in red
    assert "12 Park Street" not in red
    assert "Product Name: Laptop" in red


def test_invoice_multi_product_extraction_and_confirmation_flow(v3_env, tmp_path: Path):
    client = v3_env
    tok_a = client.post("/api/auth/register", json={"email": "inv_a@example.com", "password": "password123", "full_name": "Buyer A"}).json()["access_token"]
    tok_b = client.post("/api/auth/register", json={"email": "inv_b@example.com", "password": "password123", "full_name": "Buyer B"}).json()["access_token"]
    ha = {"Authorization": f"Bearer {tok_a}"}
    hb = {"Authorization": f"Bearer {tok_b}"}

    pdf_path = tmp_path / "gst_invoice.pdf"
    _make_sample_gst_invoice_pdf(pdf_path)

    # Unauthenticated upload rejected
    assert client.post("/api/invoices/upload", files={"file": ("gst.pdf", pdf_path.read_bytes(), "application/pdf")}).status_code == 401

    # Upload multi-product GST invoice
    up = client.post("/api/invoices/upload", headers=ha, files={"file": ("gst_invoice.pdf", pdf_path.read_bytes(), "application/pdf")})
    assert up.status_code == 201, up.text
    inv = up.json()
    assert inv["ocr_method"] == "pymupdf_text"
    assert inv["invoice_meta"]["gstin"] == "29ABCDE1234F1Z5"
    assert inv["invoice_meta"]["invoice_number"] == "INV-2026-8841"
    assert len(inv["items"]) == 2
    assert inv["items"][0]["model_number"] == "AX14-2025"
    assert inv["items"][0]["purchase_price"] == 57990.0
    assert inv["items"][1]["ambiguous_identity"] is True  # Missing brand/model on mouse line

    inv_id = inv["id"]

    # Cross-user IDOR check on invoice GET, download, confirm, delete
    assert client.get(f"/api/invoices/{inv_id}", headers=hb).status_code == 404
    assert client.get(f"/api/invoices/{inv_id}/download", headers=hb).status_code == 404
    assert client.delete(f"/api/invoices/{inv_id}", headers=hb).status_code == 404

    # Ambiguous identity requires explicit confirmation when brand/model missing
    bad_conf = client.post(
        f"/api/invoices/{inv_id}/confirm",
        headers=ha,
        json={"item_index": 1, "product_name": "NovaMouse Pro", "category": "other"},
    )
    assert bad_conf.status_code == 400

    # Confirm item 0 -> creates Product, Vault invoice, and runs VERIXA verification pipeline
    conf = client.post(
        f"/api/invoices/{inv_id}/confirm",
        headers=ha,
        json={
            "item_index": 0,
            "product_name": "AeroTech Aero 14 Ultrabook",
            "brand": "AeroTech",
            "model_number": "AX14-2025",
            "serial_number": "SN-AX14-9901",
            "category": "laptop",
            "purchase_price": 57990,
            "warranty": "1 year onsite",
            "seller_name": "MegaTech Retail India Pvt Ltd",
            "gstin": "29ABCDE1234F1Z5",
            "invoice_number": "INV-2026-8841",
            "invoice_date": "2026-11-15",
        },
    )
    assert conf.status_code == 201, conf.text
    res = conf.json()
    assert res["status"] == "complete"
    assert res["price_display"] == "INR 57,990"
    assert "invoice_extracted" in res["provenance_layers"]

    # Owner download & delete work cleanly
    dl = client.get(f"/api/invoices/{inv_id}/download", headers=ha)
    assert dl.status_code == 200
    assert dl.headers.get("x-content-type-options") == "nosniff"

    d = client.delete(f"/api/invoices/{inv_id}", headers=ha)
    assert d.status_code == 200 and d.json()["deleted"] is True
    assert client.get(f"/api/invoices/{inv_id}", headers=ha).status_code == 404


def test_invoice_image_upload_honest_ocr_fallback_and_magic_reject(v3_env):
    client = v3_env
    tok = client.post("/api/auth/demo").json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    # Reject fake PNG
    bad = client.post("/api/invoices/upload", headers=hdr, files={"file": ("bill.png", b"not-a-png", "image/png")})
    assert bad.status_code == 400

    # Valid PNG with no Gemini key / Tesseract returns honest ocr_unavailable (never fabricates fields)
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    ok = client.post("/api/invoices/upload", headers=hdr, files={"file": ("scanned_bill.png", tiny_png, "image/png")})
    assert ok.status_code == 201
    data = ok.json()
    assert data["ocr_method"] == "unavailable"
    assert data["status"] == "ocr_unavailable"
    assert data["items"] == []


def test_smart_shopping_exact_matching_nl_parsing_and_honest_coverage(v3_env):
    client = v3_env
    tok = client.post("/api/auth/demo").json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    # 1. Normal user search without demo flag NEVER fabricates Amazon/Flipkart results
    real_search = client.post(
        "/api/shopping/search",
        headers=hdr,
        json={"query": "Best laptop under ₹60,000 for coding and college", "include_demo": False},
    )
    assert real_search.status_code == 200
    rs = real_search.json()
    assert rs["listings"] == []
    assert rs["parsed_requirements"]["budget_inr"] == 60000.0
    assert rs["parsed_requirements"]["category"] == "laptop"
    assert all(c["status"] == "requires_credentials" for c in rs["source_coverage"])

    # 2. Explicit DEMO DATA search returns INR listings, matches exact variants, separates 8GB vs 16GB, ranks transparently
    demo_search = client.post(
        "/api/shopping/search",
        headers=hdr,
        json={
            "query": "Best laptop under ₹60,000 for coding and college",
            "min_ram_gb": 16,
            "include_demo": True,
        },
    )
    assert demo_search.status_code == 200
    ds = demo_search.json()
    assert ds["is_demo"] is True
    assert len(ds["listings"]) == 3  # Aero 14 16GB (Amazon), Aero 14 16GB (Flipkart), Aero 14 8GB (Croma)

    # Exact variant matching: two 16GB AX14-2025-IN listings grouped together; 8GB AX14-2025-8G-IN separated!
    exact_groups = [m for m in ds["matches"] if len(m["listing_ids"]) == 2]
    assert len(exact_groups) == 1
    assert exact_groups[0]["match_status"] == "EXACT_MATCH"
    assert "16 GB" in exact_groups[0]["variant_label"]

    # Recommendation ranking puts 16GB within-budget options ahead of 8GB
    top_rec = ds["recommendations"][0]
    top_listing = next(l for l in ds["listings"] if l["id"] == top_rec["listing_id"])
    assert top_listing["ram"] == "16 GB"
    assert any("16 GB" in w for w in top_rec["why_matches"])

    # 3. Verify selected listing via existing VERIXA pipeline
    verify_resp = client.post(
        "/api/shopping/verify-listing",
        headers=hdr,
        json={"listing_ids": exact_groups[0]["listing_ids"], "category": "laptop"},
    )
    assert verify_resp.status_code == 201, verify_resp.text
    vr = verify_resp.json()
    assert vr["status"] == "complete"
    assert vr["conflicts_count"] >= 1  # Battery 9h vs 20h conflict detected across matched seller listings


def test_product_matching_separates_variants_and_flags_uncertain():
    listings = [
        {"id": 1, "platform": "Amazon", "title": "Model X 8GB", "brand": "Acme", "model_number": "MX1", "sku": "MX1-8G-IN", "ram": "8 GB", "storage": "256 GB", "colour": "Black", "region_variant": "IN"},
        {"id": 2, "platform": "Flipkart", "title": "Model X 16GB", "brand": "Acme", "model_number": "MX1", "sku": "MX1-16G-IN", "ram": "16 GB", "storage": "256 GB", "colour": "Black", "region_variant": "IN"},
        {"id": 3, "platform": "Croma", "title": "Model X Unspecified", "brand": None, "model_number": None, "sku": None, "ram": None, "storage": None, "colour": None, "region_variant": None},
    ]
    groups = match_shopping_listings(listings)
    assert len(groups) == 3
    assert any(g["match_status"] == "POSSIBLE_MATCH" and g["listing_ids"] == [3] for g in groups)
