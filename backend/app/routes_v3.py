from __future__ import annotations

import logging
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import auth, models
from app.config import ALLOWED_INVOICE_EXTENSIONS, DEFAULT_FEATURE_FLAGS, UPLOAD_DIR, settings
from app.database import get_db
from app.routes import _build_analysis_detail
from app.services.file_parser import read_upload_limited, validate_upload_magic
from app.services.invoice_extraction_service import extract_invoice_structured
from app.services.invoice_ocr_service import extract_invoice_text, redact_customer_pii
from app.services.manufacturer_data_service import fetch_manufacturer_source
from app.services.pipeline import run_analysis_pipeline
from app.services.product_report_service import build_provenance_layers
from app.services.shopping_search_service import execute_shopping_search
from app.services.shopping_source_adapters import get_all_adapters

logger = logging.getLogger("verixa.routes_v3")
router = APIRouter(prefix="/api")

SAFE_INVOICE_MIME: Dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def _require_flag(db: Session, flag_name: str) -> None:
    row = db.get(models.AppSettings, 1)
    flags = dict(DEFAULT_FEATURE_FLAGS)
    if row and row.feature_flags_json:
        flags.update(row.feature_flags_json)
    if not flags.get(flag_name, True):
        raise HTTPException(
            status_code=503,
            detail=f"Feature '{flag_name}' is currently disabled in Settings.",
        )


def _sanitize_filename(name: str) -> str:
    base = Path(name).name
    return re.sub(r"[^A-Za-z0-9._\-\s()]", "_", base).strip()[:200] or "invoice"


class ShoppingSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    category: Optional[str] = Field(default="all", max_length=64)
    budget_inr: Optional[float] = Field(default=None, ge=100, le=10_000_000)
    brand: Optional[str] = Field(default=None, max_length=120)
    min_ram_gb: Optional[int] = Field(default=None, ge=1, le=512)
    min_storage_gb: Optional[int] = Field(default=None, ge=1, le=16384)
    intended_usage: Optional[str] = Field(default=None, max_length=200)
    direct_urls: List[str] = Field(default_factory=list, max_length=6)
    include_demo: bool = False


class VerifyShoppingListingRequest(BaseModel):
    listing_ids: List[int] = Field(..., min_length=1, max_length=5)
    category: str = Field(default="laptop", max_length=64)
    manufacturer_url: Optional[str] = Field(default=None, max_length=1024)


class ConfirmInvoiceRequest(BaseModel):
    item_index: int = Field(default=0, ge=0, le=50)
    product_name: str = Field(..., min_length=1, max_length=255)
    brand: Optional[str] = Field(default=None, max_length=120)
    model_number: Optional[str] = Field(default=None, max_length=120)
    serial_number: Optional[str] = Field(default=None, max_length=120)
    category: str = Field(default="laptop", max_length=64)
    purchase_price: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    currency: str = Field(default="INR", max_length=16)
    warranty: Optional[str] = Field(default=None, max_length=255)
    seller_name: Optional[str] = Field(default=None, max_length=255)
    gstin: Optional[str] = Field(default=None, max_length=32)
    invoice_number: Optional[str] = Field(default=None, max_length=80)
    invoice_date: Optional[str] = Field(default=None, max_length=32)
    manufacturer_url: Optional[str] = Field(default=None, max_length=1024)
    confirm_ambiguous_identity: bool = False


# ==================== SMART SHOPPING ====================
@router.get("/shopping/sources", tags=["shopping"])
def list_shopping_sources(
    db: Session = Depends(get_db),
    _current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_SHOPPING")
    sources = []
    for adapter in get_all_adapters():
        cov = adapter.availability()
        sources.append({
            "platform": cov.platform,
            "display_name": cov.display_name,
            "available": cov.available,
            "status": cov.status,
            "message": cov.message,
            "required_env_vars": cov.required_env_vars,
        })
    sources.append({
        "platform": "direct_urls",
        "display_name": "Direct Product URLs (Amazon.in, Flipkart, Croma, Reliance, Manufacturer)",
        "available": True,
        "status": "ready",
        "message": "Paste any permitted public product URL to fetch real prices, images, and specs safely.",
        "required_env_vars": [],
    })
    return {"sources": sources}


@router.post("/shopping/search", tags=["shopping"])
def search_shopping(
    payload: ShoppingSearchRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_SHOPPING")
    return execute_shopping_search(
        db=db,
        owner_id=current_user.id,
        query=payload.query,
        category=payload.category,
        budget_inr=payload.budget_inr,
        brand=payload.brand,
        min_ram_gb=payload.min_ram_gb,
        min_storage_gb=payload.min_storage_gb,
        intended_usage=payload.intended_usage,
        direct_urls=payload.direct_urls,
        include_demo=payload.include_demo,
    )


@router.get("/shopping/searches", tags=["shopping"])
def list_past_searches(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_SHOPPING")
    q = (
        db.query(models.ShoppingSearch)
        .filter(models.ShoppingSearch.owner_id == current_user.id)
        .order_by(models.ShoppingSearch.created_at.desc())
    )
    total = q.count()
    rows = q.offset(offset).limit(limit).all()
    return {
        "total": total,
        "items": [
            {
                "id": r.id,
                "query": r.query,
                "category": r.category,
                "budget_inr": r.budget_inr,
                "is_demo": r.is_demo,
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }


@router.post("/shopping/verify-listing", status_code=201, tags=["shopping"])
def verify_shopping_listing(
    payload: VerifyShoppingListingRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    """Run the existing VERIXA verification pipeline on selected Smart Shopping listing(s)."""
    _require_flag(db, "FEATURE_SHOPPING")
    listings = (
        db.query(models.ShoppingListing)
        .filter(
            models.ShoppingListing.id.in_(payload.listing_ids),
            models.ShoppingListing.owner_id == current_user.id,
        )
        .all()
    )
    if len(listings) != len(payload.listing_ids):
        raise HTTPException(status_code=404, detail="One or more requested listings not found.")

    primary = listings[0]
    is_demo = any(l.is_demo for l in listings)

    product = models.Product(
        owner_id=current_user.id,
        name=primary.title[:255],
        brand=primary.brand,
        model_number=primary.model_number or primary.sku,
        category=payload.category if payload.category in ("laptop", "smartphone", "other") else "laptop",
        primary_image_url=primary.image_url,
        primary_image_attribution=f"{primary.platform}" if primary.image_url else None,
        gallery_images_json=[{"url": primary.image_url, "source_url": primary.product_url, "source_title": primary.platform, "origin": "shopping_listing"}]
        if primary.image_url
        else None,
        price_display=f"INR {int(primary.price_inr):,}" if primary.price_inr is not None else None,
        colour=primary.colour,
        region_variant=primary.region_variant,
        is_sample=is_demo,
    )
    db.add(product)
    db.flush()

    app_settings = db.get(models.AppSettings, 1)
    threshold = app_settings.freshness_threshold_days if app_settings else settings.default_freshness_days

    analysis = models.AnalysisHistory(
        owner_id=current_user.id,
        product_id=product.id,
        status="queued",
        mode="gemini" if settings.has_gemini_key else "local_demo",
        is_sample=is_demo,
        progress_message="Queued from Smart Shopping...",
        freshness_threshold_days=threshold,
    )
    db.add(analysis)
    db.flush()

    for l in listings:
        # Use direct URL fetch when available, else use retrieved listing text
        if l.product_url and not l.is_demo:
            db.add(
                models.Source(
                    product_id=product.id,
                    analysis_id=analysis.id,
                    source_type="url",
                    title=f"{l.platform} — {l.title[:180]}",
                    url=l.product_url,
                    is_sample=l.is_demo,
                    fetch_status="pending",
                )
            )
        else:
            db.add(
                models.Source(
                    product_id=product.id,
                    analysis_id=analysis.id,
                    source_type="manual",
                    title=f"{l.platform} Seller Listing ({l.seller or 'Seller'})",
                    raw_text=l.raw_text or l.title,
                    published_date=l.fetched_at.strftime("%Y-%m-%d"),
                    is_sample=l.is_demo,
                    fetch_status="pending",
                )
            )

    if payload.manufacturer_url and payload.manufacturer_url.strip():
        db.add(
            models.Source(
                product_id=product.id,
                analysis_id=analysis.id,
                source_type="url",
                title="Manufacturer Official Source",
                url=payload.manufacturer_url.strip()[:1024],
                is_sample=is_demo,
                fetch_status="pending",
            )
        )

    for l in listings:
        l.linked_analysis_id = analysis.id

    db.commit()
    run_analysis_pipeline(analysis.id, is_rerun=False)
    db.expire_all()
    return _build_analysis_detail(db, analysis.id, current_user.id)


# ==================== AI INVOICE UPLOAD ====================
def _invoice_to_dict(inv: models.InvoiceExtraction) -> Dict[str, Any]:
    return {
        "id": inv.id,
        "product_id": inv.product_id,
        "analysis_id": inv.analysis_id,
        "original_filename": inv.original_filename,
        "mime_type": inv.mime_type,
        "size_bytes": inv.size_bytes,
        "sha256_hash": inv.sha256_hash,
        "ocr_method": inv.ocr_method,
        "invoice_meta": inv.invoice_meta_json,
        "items": inv.extracted_items_json,
        "confirmed_item_index": inv.confirmed_item_index,
        "status": inv.status,
        "created_at": inv.created_at,
    }


@router.post("/invoices/upload", status_code=201, tags=["invoice"])
async def upload_invoice(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_INVOICE")
    orig_name = _sanitize_filename(file.filename or "invoice.pdf")
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_INVOICE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported invoice file type '{ext}'. Allowed: PDF, JPG, JPEG, PNG.",
        )

    try:
        data = await read_upload_limited(file, settings.max_upload_bytes)
    except ValueError as exc:
        if str(exc).startswith("FILE_TOO_LARGE"):
            raise HTTPException(status_code=413, detail=f"Invoice exceeds {settings.max_upload_size_mb} MB limit.") from exc
        raise

    if not data:
        raise HTTPException(status_code=400, detail="Invoice file is empty.")
    if not validate_upload_magic(ext, data):
        raise HTTPException(status_code=400, detail=f"Uploaded file contents do not match '{ext}'.")

    inv_dir = UPLOAD_DIR / "invoices"
    inv_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = inv_dir / stored_name
    dest.write_bytes(data)

    safe_mime = SAFE_INVOICE_MIME.get(ext, "application/octet-stream")
    ocr_res = extract_invoice_text(dest, safe_mime)
    redacted_text = redact_customer_pii(ocr_res.raw_text) if ocr_res.raw_text else ""
    structured = extract_invoice_structured(redacted_text)

    inv = models.InvoiceExtraction(
        owner_id=current_user.id,
        original_filename=orig_name,
        stored_path=str(dest),
        sha256_hash=auth.compute_sha256(data),
        mime_type=safe_mime,
        size_bytes=len(data),
        ocr_method=ocr_res.ocr_method,
        raw_ocr_text=redacted_text or None,
        invoice_meta_json=structured["invoice_meta"],
        extracted_items_json=structured["items"],
        status="ocr_unavailable" if ocr_res.ocr_method == "unavailable" else "pending_confirmation",
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)

    payload = _invoice_to_dict(inv)
    payload["ocr_message"] = ocr_res.message
    payload["mode_used"] = structured["mode_used"]
    return payload


@router.get("/invoices", tags=["invoice"])
def list_invoices(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_INVOICE")
    q = (
        db.query(models.InvoiceExtraction)
        .filter(models.InvoiceExtraction.owner_id == current_user.id)
        .order_by(models.InvoiceExtraction.created_at.desc(), models.InvoiceExtraction.id.desc())
    )
    total = q.count()
    rows = q.offset(offset).limit(limit).all()
    return {"total": total, "items": [_invoice_to_dict(r) for r in rows]}


@router.get("/invoices/{invoice_id}", tags=["invoice"])
def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_INVOICE")
    inv = db.get(models.InvoiceExtraction, invoice_id)
    if inv is None or inv.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail=f"Invoice #{invoice_id} not found.")
    return _invoice_to_dict(inv)


@router.get("/invoices/{invoice_id}/download", tags=["invoice"])
def download_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_INVOICE")
    inv = db.get(models.InvoiceExtraction, invoice_id)
    if inv is None or inv.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail=f"Invoice #{invoice_id} not found.")
    p = Path(inv.stored_path).resolve()
    if not p.exists() or UPLOAD_DIR.resolve() not in p.parents:
        raise HTTPException(status_code=404, detail="Stored invoice file missing.")
    safe_name = _sanitize_filename(inv.original_filename)
    return FileResponse(
        path=str(p),
        media_type=SAFE_INVOICE_MIME.get(p.suffix.lower(), "application/octet-stream"),
        filename=safe_name,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "Cache-Control": "no-store",
        },
    )


@router.delete("/invoices/{invoice_id}", tags=["invoice"])
def delete_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_INVOICE")
    inv = db.get(models.InvoiceExtraction, invoice_id)
    if inv is None or inv.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail=f"Invoice #{invoice_id} not found.")
    p = Path(inv.stored_path).resolve()
    if p.exists() and UPLOAD_DIR.resolve() in p.parents:
        try:
            p.unlink()
        except OSError:
            pass
    db.delete(inv)
    db.commit()
    return {"deleted": True, "id": invoice_id}


@router.post("/invoices/{invoice_id}/confirm", status_code=201, tags=["invoice"])
def confirm_invoice_and_verify(
    invoice_id: int,
    payload: ConfirmInvoiceRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    """
    Confirm/edit extracted invoice fields -> create Product + Evidence Vault record ->
    optionally fetch manufacturer URL -> run the existing VERIXA verification pipeline.
    """
    _require_flag(db, "FEATURE_INVOICE")
    inv = db.get(models.InvoiceExtraction, invoice_id)
    if inv is None or inv.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail=f"Invoice #{invoice_id} not found.")

    if not (payload.brand and payload.model_number) and not payload.confirm_ambiguous_identity:
        raise HTTPException(
            status_code=400,
            detail="Brand or Model Number is missing (ambiguous product identity). Fill them in or check 'confirm_ambiguous_identity' to proceed.",
        )

    price_disp = f"{payload.currency} {int(payload.purchase_price):,}" if payload.purchase_price is not None else None
    product = models.Product(
        owner_id=current_user.id,
        name=payload.product_name.strip(),
        brand=payload.brand.strip() if payload.brand else None,
        model_number=payload.model_number.strip() if payload.model_number else None,
        category=payload.category if payload.category in ("laptop", "smartphone", "other") else "laptop",
        price_display=price_disp,
        is_sample=False,
    )
    db.add(product)
    db.flush()

    app_settings = db.get(models.AppSettings, 1)
    threshold = app_settings.freshness_threshold_days if app_settings else settings.default_freshness_days

    analysis = models.AnalysisHistory(
        owner_id=current_user.id,
        product_id=product.id,
        status="queued",
        mode="gemini" if settings.has_gemini_key else "local_demo",
        is_sample=False,
        progress_message="Creating product profile from confirmed invoice...",
        freshness_threshold_days=threshold,
    )
    db.add(analysis)
    db.flush()

    # Build sanitized purchase-evidence source from confirmed invoice (no customer PII)
    invoice_lines = [
        "Document Type: Purchase Invoice (User Confirmed — Proof of Purchase Only)",
        f"Product Name: {product.name}",
    ]
    if product.brand:
        invoice_lines.append(f"Brand: {product.brand}")
    if product.model_number:
        invoice_lines.append(f"Model Number: {product.model_number}")
    if payload.serial_number:
        invoice_lines.append(f"Serial Number: {payload.serial_number.strip()}")
    if price_disp:
        invoice_lines.append(f"Price: {price_disp}")
    if payload.warranty:
        invoice_lines.append(f"Warranty: {payload.warranty.strip()}")
    if payload.seller_name:
        invoice_lines.append(f"Seller: {payload.seller_name.strip()}")
    if payload.gstin:
        invoice_lines.append(f"Seller GSTIN: {payload.gstin.strip()}")
    if payload.invoice_number:
        invoice_lines.append(f"Invoice Number: {payload.invoice_number.strip()}")
    if payload.invoice_date:
        invoice_lines.append(f"Published Date: {payload.invoice_date.strip()[:10]}")

    db.add(
        models.Source(
            product_id=product.id,
            analysis_id=analysis.id,
            source_type="manual",
            title=f"Purchase Invoice ({inv.original_filename})",
            raw_text="\n".join(invoice_lines),
            published_date=payload.invoice_date.strip()[:10] if payload.invoice_date else None,
            is_sample=False,
            fetch_status="pending",
        )
    )

    mfg_data, mfg_note = fetch_manufacturer_source(
        payload.manufacturer_url, product.brand, product.model_number
    )
    if mfg_data:
        db.add(
            models.Source(
                product_id=product.id,
                analysis_id=analysis.id,
                source_type="url",
                title=f"Manufacturer: {mfg_data['title'][:180]}",
                url=mfg_data["url"][:1024],
                raw_text=mfg_data["raw_text"],
                published_date=mfg_data["published_date"][:10] if mfg_data["published_date"] else None,
                is_sample=False,
                fetch_status="ok",
            )
        )
        if mfg_data["primary_image_url"] and not product.primary_image_url:
            product.primary_image_url = mfg_data["primary_image_url"]
            product.primary_image_attribution = f"{mfg_data['title']} (Manufacturer URL)"

    # Register private invoice in owner's Evidence Vault (without exposing PII publicly)
    db.add(
        models.VaultItem(
            owner_id=current_user.id,
            product_id=product.id,
            analysis_id=analysis.id,
            item_type="invoice",
            title=f"Invoice — {product.name}",
            original_filename=inv.original_filename,
            stored_path=inv.stored_path,
            mime_type=inv.mime_type,
            size_bytes=inv.size_bytes,
            sha256_hash=inv.sha256_hash,
            metadata_json={"invoice_id": inv.id, "seller": payload.seller_name, "invoice_number": payload.invoice_number},
            is_sample=False,
        )
    )

    inv.product_id = product.id
    inv.analysis_id = analysis.id
    inv.confirmed_item_index = payload.item_index
    inv.status = "confirmed"
    db.commit()

    run_analysis_pipeline(analysis.id, is_rerun=False)
    db.expire_all()
    detail = _build_analysis_detail(db, analysis.id, current_user.id)
    out = detail.model_dump()
    out["provenance_layers"] = build_provenance_layers(detail)
    out["manufacturer_note"] = mfg_note
    return out


# ----------------- Admin API Integration Status -----------------
class IntegrationTestRequest(BaseModel):
    provider_id: str = Field(..., min_length=2, max_length=64)


@router.get("/integrations/status", tags=["integrations"])
def get_integrations_status(
    _current_user: models.User = Depends(auth.get_current_user),
):
    """Return safe connection metadata for external APIs without exposing secrets."""
    from app.services.integration_status_service import get_all_integrations_status

    return {"providers": get_all_integrations_status()}


@router.post("/integrations/test", tags=["integrations"])
def test_integration_connection(
    payload: IntegrationTestRequest,
    _current_user: models.User = Depends(auth.get_current_user),
):
    """Run a live connectivity check for a configured integration without exposing secrets."""
    from app.services.integration_status_service import (
        get_all_integrations_status,
        test_gemini_connection,
    )

    pid = payload.provider_id.strip().lower()
    if pid == "gemini":
        result = test_gemini_connection()
    elif pid in ("amazon_in", "flipkart"):
        providers = {p["provider_id"]: p for p in get_all_integrations_status()}
        info = providers.get(pid, {})
        if not info.get("configured"):
            result = {
                "provider_id": pid,
                "ok": False,
                "status": "not_configured",
                "message": f"Missing credentials: {', '.join(info.get('missing_credentials') or [])}",
            }
        else:
            result = {
                "provider_id": pid,
                "ok": True,
                "status": info.get("connection_status") or "configured_untested",
                "message": "Credentials are configured in backend .env. Run a Smart Shopping search to execute a live query.",
            }
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported provider_id '{payload.provider_id}'.")

    return {"result": result, "providers": get_all_integrations_status()}
