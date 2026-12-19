from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app import auth, models
from app.config import (
    ALLOWED_REVIEW_EXTENSIONS,
    ALLOWED_VAULT_EXTENSIONS,
    DEFAULT_FEATURE_FLAGS,
    UPLOAD_DIR,
    settings,
)
from app.database import get_db
from app.engines.certifications import match_manual_certification_record
from app.engines.complaints import (
    parse_reviews_file,
    summarize_complaint_patterns,
    tag_reviews_batch,
)
from app.engines.conditions import CATEGORY_LABELS
from app.engines.ledger import diff_snapshots
from app.engines.limitations import compute_limitations
from app.engines.missing_info import REQUIRED_FIELDS_BY_CATEGORY
from app.engines.network import build_contradiction_network
from app.schemas import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthTokenResponse,
    ManualCertificationRecordRequest,
    UserOut,
)
from app.services.file_parser import read_upload_limited, validate_upload_magic

SAFE_DOWNLOAD_MIME: Dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".json": "application/json",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

ALLOWED_PRODUCT_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
MAX_PRODUCT_IMAGE_BYTES = 5 * 1024 * 1024
_IMAGE_FILENAME_RE = re.compile(r"^[0-9a-f]{32}\.(png|jpg|jpeg|webp)$")

logger = logging.getLogger("verixa.routes_v2")
router = APIRouter(prefix="/api")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _get_flags(db: Session) -> Dict[str, bool]:
    row = db.get(models.AppSettings, 1)
    flags = dict(DEFAULT_FEATURE_FLAGS)
    if row and row.feature_flags_json:
        flags.update(row.feature_flags_json)
    return flags


def _require_flag(db: Session, flag_name: str) -> None:
    if not _get_flags(db).get(flag_name, True):
        raise HTTPException(
            status_code=503,
            detail=f"Feature '{flag_name}' is currently disabled in Settings.",
        )


def _get_owned_analysis(db: Session, analysis_id: int, user: models.User) -> models.AnalysisHistory:
    analysis = db.get(models.AnalysisHistory, analysis_id)
    if analysis is None or analysis.owner_id != user.id:
        raise HTTPException(status_code=404, detail=f"Analysis #{analysis_id} not found.")
    return analysis


def _get_owned_product(db: Session, product_id: int, user: models.User) -> models.Product:
    prod = db.get(models.Product, product_id)
    if prod is None or prod.owner_id != user.id:
        raise HTTPException(status_code=404, detail=f"Product #{product_id} not found.")
    return prod


def _sanitize_filename(name: str) -> str:
    base = Path(name).name
    return re.sub(r"[^A-Za-z0-9._\-\s()]", "_", base).strip()[:200] or "file"


def _ev_dict(ev: Optional[models.Evidence], src_map: Dict[int, models.Source]) -> Optional[Dict[str, Any]]:
    if ev is None:
        return None
    s = src_map.get(ev.source_id)
    return {
        "id": ev.id,
        "source_id": ev.source_id,
        "source_title": s.title if s else "Unknown",
        "reliability_category": s.reliability_category if s else "Unknown",
        "page": ev.page,
        "url": ev.url,
        "snippet": ev.snippet,
        "verified_in_source": ev.verified_in_source,
    }


# ==================== AUTH ENDPOINTS ====================
@router.post("/auth/register", response_model=AuthTokenResponse, status_code=201, tags=["auth"])
def register_user(payload: AuthRegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="Valid email address required.")
    if db.query(models.User).filter(models.User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = models.User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=auth.hash_password(payload.password),
        is_demo=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = auth.create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=UserOut.model_validate(user, from_attributes=True))


@router.post("/auth/login", response_model=AuthTokenResponse, tags=["auth"])
def login_user(payload: AuthLoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{email}"
    auth.check_login_rate_limit(rate_key)

    user = db.query(models.User).filter(models.User.email == email).first()
    if user is None or not auth.verify_password(payload.password, user.password_hash):
        auth.record_failed_login(rate_key)
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    auth.clear_failed_logins(rate_key)
    token = auth.create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=UserOut.model_validate(user, from_attributes=True))


@router.post("/auth/demo", response_model=AuthTokenResponse, tags=["auth"])
def login_demo_user(db: Session = Depends(get_db)):
    if not settings.is_demo_auth_enabled:
        raise HTTPException(status_code=403, detail="Demo user sign-in is disabled in this environment.")
    demo = auth.ensure_demo_user(db)
    token = auth.create_access_token(demo.id, demo.email)
    return AuthTokenResponse(access_token=token, user=UserOut.model_validate(demo, from_attributes=True))


@router.get("/auth/me", response_model=UserOut, tags=["auth"])
def get_me(current_user: models.User = Depends(auth.get_current_user)):
    return UserOut.model_validate(current_user, from_attributes=True)


# ==================== PHASE 1: IDENTITY & LEDGER ====================
@router.get("/analyses/{analysis_id}/identity", tags=["identity"])
def get_analysis_identity(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_IDENTITY")
    analysis = _get_owned_analysis(db, analysis_id, current_user)
    product = db.get(models.Product, analysis.product_id)

    sources = db.query(models.Source).filter(models.Source.analysis_id == analysis_id).all()
    src_map = {s.id: s for s in sources}
    ev_map = {
        e.id: e
        for e in db.query(models.Evidence).filter(models.Evidence.analysis_id == analysis_id).all()
    }
    checks = (
        db.query(models.ProductIdentityCheck)
        .filter(models.ProductIdentityCheck.analysis_id == analysis_id)
        .order_by(models.ProductIdentityCheck.id.asc())
        .all()
    )
    items = []
    for c in checks:
        src = src_map.get(c.source_id)
        items.append({
            "id": c.id,
            "source_id": c.source_id,
            "source_title": src.title if src else "Unknown",
            "source_type": src.source_type if src else "unknown",
            "reliability_category": src.reliability_category if src else "Unknown",
            "status": c.status,
            "excluded_from_conflicts": c.excluded_from_conflicts,
            "target_fields": c.target_fields_json,
            "source_fields": c.source_fields_json,
            "field_comparisons": c.field_comparisons_json,
            "reason": c.reason,
            "evidence": [
                _ev_dict(ev_map[eid], src_map)
                for eid in (c.evidence_ids or [])
                if eid in ev_map
            ],
        })

    return {
        "analysis_id": analysis_id,
        "product_name": product.name if product else "",
        "target_brand": product.brand if product else None,
        "target_model": product.model_number if product else None,
        "rule_table": [
            {"status": "EXACT_MATCH", "rule": "Brand and model match with zero disagreements on SKU, generation, colour, or region code."},
            {"status": "POSSIBLE_MATCH", "rule": "Partial match with no contradictions, but missing model/SKU confirmation."},
            {"status": "VARIANT_MISMATCH", "rule": "Explicit mismatch in brand, model, SKU, generation, colour, or region code. Excluded from spec-conflict detection."},
            {"status": "INSUFFICIENT_INFO", "rule": "Insufficient overlapping identity fields extracted to confirm product match."},
        ],
        "checks": items,
    }


@router.get("/products/{product_id}/snapshots", tags=["ledger"])
def list_product_snapshots(
    product_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_LEDGER")
    prod = _get_owned_product(db, product_id, current_user)
    q = (
        db.query(models.PromiseSnapshot)
        .filter(models.PromiseSnapshot.product_id == product_id, models.PromiseSnapshot.owner_id == current_user.id)
        .order_by(models.PromiseSnapshot.snapshot_number.desc(), models.PromiseSnapshot.id.desc())
    )
    total = q.count()
    snaps = q.offset(offset).limit(limit).all()
    return {
        "product_id": product_id,
        "product_name": prod.name,
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "id": s.id,
                "analysis_id": s.analysis_id,
                "snapshot_number": s.snapshot_number,
                "listing_text_hash": s.listing_text_hash,
                "identity_fingerprint": s.identity_fingerprint,
                "results_summary": s.results_summary_json,
                "specs_count": len(s.specs_json or {}),
                "claims_count": len(s.claims_json or []),
                "sources_count": len(s.sources_json or []),
                "specs": s.specs_json,
                "claims": s.claims_json,
                "is_sample": s.is_sample,
                "created_at": s.created_at,
            }
            for s in snaps
        ],
    }


@router.get("/products/{product_id}/snapshots/diff", tags=["ledger"])
def get_snapshot_diff(
    product_id: int,
    from_id: int = Query(..., alias="from", ge=1),
    to_id: int = Query(..., alias="to", ge=1),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_LEDGER")
    _get_owned_product(db, product_id, current_user)
    s_from = db.get(models.PromiseSnapshot, from_id)
    s_to = db.get(models.PromiseSnapshot, to_id)
    if (
        s_from is None
        or s_to is None
        or s_from.product_id != product_id
        or s_to.product_id != product_id
        or s_from.owner_id != current_user.id
        or s_to.owner_id != current_user.id
    ):
        raise HTTPException(status_code=404, detail="Requested snapshots not found for this product.")

    changes = diff_snapshots(
        {
            "identity_fingerprint": s_from.identity_fingerprint,
            "specs_json": s_from.specs_json,
            "claims_json": s_from.claims_json,
        },
        {
            "identity_fingerprint": s_to.identity_fingerprint,
            "specs_json": s_to.specs_json,
            "claims_json": s_to.claims_json,
        },
    )
    return {
        "product_id": product_id,
        "from_snapshot": {
            "id": s_from.id,
            "snapshot_number": s_from.snapshot_number,
            "listing_text_hash": s_from.listing_text_hash,
            "identity_fingerprint": s_from.identity_fingerprint,
            "created_at": s_from.created_at,
        },
        "to_snapshot": {
            "id": s_to.id,
            "snapshot_number": s_to.snapshot_number,
            "listing_text_hash": s_to.listing_text_hash,
            "identity_fingerprint": s_to.identity_fingerprint,
            "created_at": s_to.created_at,
        },
        "change_count": len(changes),
        "changes": changes,
    }


# ==================== PHASE 2: CONDITIONS & NETWORK ====================
@router.get("/analyses/{analysis_id}/conditions", tags=["conditions"])
def get_purchase_conditions(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_CONDITIONS")
    _get_owned_analysis(db, analysis_id, current_user)
    sources = db.query(models.Source).filter(models.Source.analysis_id == analysis_id).all()
    src_map = {s.id: s for s in sources}
    ev_map = {
        e.id: e
        for e in db.query(models.Evidence).filter(models.Evidence.analysis_id == analysis_id).all()
    }
    rows = (
        db.query(models.PurchaseCondition)
        .filter(models.PurchaseCondition.analysis_id == analysis_id)
        .order_by(models.PurchaseCondition.category.asc(), models.PurchaseCondition.id.asc())
        .all()
    )
    return {
        "analysis_id": analysis_id,
        "total": len(rows),
        "conditions": [
            {
                "id": r.id,
                "category": r.category,
                "category_label": CATEGORY_LABELS.get(r.category, r.category),
                "clause_text": r.clause_text,
                "plain_explanation": r.plain_explanation,
                "location": r.location,
                "source_id": r.source_id,
                "source_title": src_map[r.source_id].title if r.source_id in src_map else "Unknown",
                "evidence": _ev_dict(ev_map.get(r.evidence_id), src_map),
            }
            for r in rows
        ],
    }


@router.get("/analyses/{analysis_id}/network", tags=["network"])
def get_contradiction_network(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_NETWORK")
    _get_owned_analysis(db, analysis_id, current_user)
    sources = db.query(models.Source).filter(models.Source.analysis_id == analysis_id).all()
    src_map = {s.id: s for s in sources}
    ev_rows = db.query(models.Evidence).filter(models.Evidence.analysis_id == analysis_id).all()
    ev_map = {
        e.id: {
            "id": e.id,
            "source_id": e.source_id,
            "snippet": e.snippet,
            "page": e.page,
            "url": e.url,
        }
        for e in ev_rows
    }
    claim_rows = db.query(models.Claim).filter(models.Claim.analysis_id == analysis_id).all()
    claims_data = [
        {
            "id": c.id,
            "source_id": c.source_id,
            "source_title": src_map[c.source_id].title if c.source_id in src_map else "Unknown",
            "claim_text": c.claim_text,
            "claim_type": c.claim_type,
            "status": c.status,
            "reason": c.reason,
            "evidence_id": c.evidence_id,
            "evidence_snippet": ev_map[c.evidence_id]["snippet"] if c.evidence_id in ev_map else None,
            "supporting_evidence_ids": c.supporting_evidence_ids or [],
            "contradicting_evidence_ids": c.contradicting_evidence_ids or [],
        }
        for c in claim_rows
    ]
    sources_data = [
        {
            "id": s.id,
            "title": s.title,
            "source_type": s.source_type,
            "reliability_category": s.reliability_category,
            "freshness_status": s.freshness_status,
            "published_date": s.published_date,
            "url": s.url,
        }
        for s in sources
    ]
    return build_contradiction_network(claims_data, sources_data, ev_map)


# ==================== PHASE 3: LIMITATIONS & CERTIFICATIONS ====================
@router.get("/analyses/{analysis_id}/limitations", tags=["limitations"])
def get_analysis_limitations(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_LIMITATIONS")
    analysis = _get_owned_analysis(db, analysis_id, current_user)
    product = db.get(models.Product, analysis.product_id)
    cat = (product.category if product else "other").lower()
    req_fields = REQUIRED_FIELDS_BY_CATEGORY.get(cat, REQUIRED_FIELDS_BY_CATEGORY["other"])

    sources = [
        {
            "fetch_status": s.fetch_status,
            "freshness_status": s.freshness_status,
        }
        for s in db.query(models.Source).filter(models.Source.analysis_id == analysis_id).all()
    ]
    vrs = [
        {
            "result_type": v.result_type,
            "field_key": v.field_key,
            "label": v.label,
            "status": v.status,
        }
        for v in db.query(models.VerificationResult).filter(models.VerificationResult.analysis_id == analysis_id).all()
    ]
    missing_cnt = sum(1 for v in vrs if v["result_type"] == "missing_field")
    present_cnt = max(0, len(req_fields) - missing_cnt)

    id_checks = [
        {"status": ic.status, "excluded_from_conflicts": ic.excluded_from_conflicts}
        for ic in db.query(models.ProductIdentityCheck).filter(models.ProductIdentityCheck.analysis_id == analysis_id).all()
    ]
    certs = [
        {"status": c.status}
        for c in db.query(models.CertificationCheck).filter(models.CertificationCheck.analysis_id == analysis_id).all()
    ]
    failed_steps = [
        sl.step_name
        for sl in db.query(models.AnalysisStepLog).filter(
            models.AnalysisStepLog.analysis_id == analysis_id,
            models.AnalysisStepLog.status == "failed",
        ).all()
    ]
    return compute_limitations(
        sources=sources,
        verification_results=vrs,
        identity_checks=id_checks,
        failed_steps=failed_steps,
        required_fields_count=len(req_fields),
        present_fields_count=present_cnt,
        certifications=certs,
    )


@router.get("/analyses/{analysis_id}/certifications", tags=["certifications"])
def get_analysis_certifications(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_CERTS")
    _get_owned_analysis(db, analysis_id, current_user)
    sources = db.query(models.Source).filter(models.Source.analysis_id == analysis_id).all()
    src_map = {s.id: s for s in sources}
    ev_map = {
        e.id: e
        for e in db.query(models.Evidence).filter(models.Evidence.analysis_id == analysis_id).all()
    }
    rows = (
        db.query(models.CertificationCheck)
        .filter(models.CertificationCheck.analysis_id == analysis_id)
        .order_by(models.CertificationCheck.id.asc())
        .all()
    )
    if not rows:
        return {
            "analysis_id": analysis_id,
            "listing_cert_status": "Not stated",
            "note": (
                "No BIS CRS (R-XXXXXXXX), ISI (CM/L-XXXXXXX), or Indian Standard (IS) number "
                "was stated in the submitted sources. Missing numbers are reported as 'Not stated', never 'uncertified'."
            ),
            "official_portals": [
                {"scheme": "BIS_CRS", "label": "BIS CRS Portal", "url": "https://www.crsbis.in/BIS/app_srv/tdc/gl/jsp/SearchByRNumber.jsp"},
                {"scheme": "BIS_ISI", "label": "BIS Manakonline Portal", "url": "https://www.manakonline.in/MANAK/ApplicationLicenceList"},
            ],
            "items": [],
        }

    return {
        "analysis_id": analysis_id,
        "listing_cert_status": "Stated",
        "note": (
            "BIS does not offer an open public REST API for automated verification. "
            "Use the official portal links below and paste the official record to verify manually."
        ),
        "items": [
            {
                "id": r.id,
                "scheme": r.scheme,
                "cert_number": r.cert_number,
                "format_valid": r.format_valid,
                "status": r.status,
                "official_portal_url": r.official_portal_url,
                "official_source_name": r.official_source_name,
                "verification_method": r.verification_method,
                "manual_record": r.manual_record_json,
                "mismatches": r.mismatches_json or [],
                "reason": r.reason,
                "verified_at": r.verified_at,
                "source_title": src_map[r.source_id].title if r.source_id in src_map else "Unknown",
                "evidence": _ev_dict(ev_map.get(r.evidence_id), src_map) if r.evidence_id else None,
            }
            for r in rows
        ],
    }


@router.post("/certifications/{cert_id}/manual-record", tags=["certifications"])
def submit_manual_certification_record(
    cert_id: int,
    payload: ManualCertificationRecordRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_CERTS")
    row = db.get(models.CertificationCheck, cert_id)
    if row is None or row.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail=f"Certification check #{cert_id} not found.")
    product = db.get(models.Product, row.product_id)

    # Parse key: value lines if user pasted raw official record text
    record_dict: Dict[str, Any] = payload.model_dump(exclude_none=True)
    if payload.raw_record_text:
        for line in payload.raw_record_text.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                kn = k.strip().lower().replace(" ", "_")
                if kn in ("cert_number", "r_number", "licence_no", "manufacturer", "brand", "model", "expiry_date", "record_status"):
                    if kn in ("r_number", "licence_no"):
                        record_dict.setdefault("cert_number", v.strip())
                    else:
                        record_dict.setdefault(kn, v.strip())

    result = match_manual_certification_record(
        expected_scheme=row.scheme,
        expected_number=row.cert_number,
        expected_brand=product.brand if product else None,
        expected_model=product.model_number if product else None,
        record=record_dict,
    )
    row.status = result.status
    row.verification_method = result.verification_method
    row.official_source_name = result.official_source_name
    row.manual_record_json = record_dict
    row.mismatches_json = result.mismatches
    row.reason = result.reason
    row.verified_at = _utcnow()
    db.commit()
    db.refresh(row)

    return {
        "id": row.id,
        "scheme": row.scheme,
        "cert_number": row.cert_number,
        "status": row.status,
        "verification_method": row.verification_method,
        "official_portal_url": row.official_portal_url,
        "official_source_name": row.official_source_name,
        "mismatches": row.mismatches_json or [],
        "reason": row.reason,
        "verified_at": row.verified_at,
    }


# ==================== PHASE 4: COMPLAINT PATTERNS ====================
@router.post("/analyses/{analysis_id}/reviews", status_code=201, tags=["complaints"])
async def upload_reviews(
    analysis_id: int,
    file: UploadFile = File(...),
    source_label: str = Form(default="Uploaded customer reviews"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_COMPLAINTS")
    analysis = _get_owned_analysis(db, analysis_id, current_user)
    orig_name = _sanitize_filename(file.filename or "reviews.csv")
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_REVIEW_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported reviews file type '{ext}'. Allowed: CSV, TXT, JSON.",
        )

    try:
        data = await read_upload_limited(file, settings.max_upload_bytes)
    except ValueError as exc:
        if str(exc).startswith("FILE_TOO_LARGE"):
            raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_size_mb} MB limit.") from exc
        raise
    if not data:
        raise HTTPException(status_code=400, detail="Reviews file is empty.")
    if not validate_upload_magic(ext, data):
        raise HTTPException(status_code=400, detail="File contents do not match allowed text format.")

    try:
        parsed = parse_reviews_file(orig_name, data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse reviews file: {exc}") from exc

    if not parsed:
        raise HTTPException(status_code=400, detail="No valid reviews found in uploaded file.")

    tags_map = tag_reviews_batch(parsed, prefer_gemini=settings.has_gemini_key)
    dates = [r.review_date[:10] for r in parsed if r.review_date]

    batch = models.ReviewBatch(
        owner_id=current_user.id,
        product_id=analysis.product_id,
        analysis_id=analysis.id,
        source_label=source_label.strip()[:255] or "Uploaded customer reviews",
        source_filename=orig_name,
        review_count=len(parsed),
        date_min=min(dates) if dates else None,
        date_max=max(dates) if dates else None,
        is_sample=analysis.is_sample and "sample" in source_label.lower(),
    )
    db.add(batch)
    db.flush()

    for r in parsed:
        cats = tags_map.get(r.review_ref, ["other"])
        excerpt = r.review_text[:240].strip()
        db.add(
            models.ReviewItem(
                batch_id=batch.id,
                analysis_id=analysis.id,
                review_ref=r.review_ref[:64],
                review_date=r.review_date[:32] if r.review_date else None,
                rating=r.rating,
                review_text=r.review_text,
                categories_json=cats,
                excerpt=excerpt,
            )
        )
    db.commit()
    return get_complaint_patterns(analysis_id, db, current_user)


@router.get("/analyses/{analysis_id}/complaints", tags=["complaints"])
def get_complaint_patterns(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_COMPLAINTS")
    _get_owned_analysis(db, analysis_id, current_user)
    app_settings = db.get(models.AppSettings, 1)
    min_reviews = (
        app_settings.min_review_count
        if (app_settings and app_settings.min_review_count)
        else settings.default_min_review_count
    )

    batches = [
        {
            "id": b.id,
            "source_label": b.source_label,
            "source_filename": b.source_filename,
            "review_count": b.review_count,
            "date_min": b.date_min,
            "date_max": b.date_max,
            "is_sample": b.is_sample,
            "created_at": b.created_at,
        }
        for b in db.query(models.ReviewBatch)
        .filter(models.ReviewBatch.analysis_id == analysis_id)
        .order_by(models.ReviewBatch.created_at.desc())
        .all()
    ]
    items = [
        {
            "review_ref": it.review_ref,
            "review_date": it.review_date,
            "rating": it.rating,
            "excerpt": it.excerpt,
            "categories": it.categories_json or ["other"],
        }
        for it in db.query(models.ReviewItem)
        .filter(models.ReviewItem.analysis_id == analysis_id)
        .all()
    ]
    claims = [
        {"claim_text": c.claim_text, "status": c.status}
        for c in db.query(models.Claim).filter(models.Claim.analysis_id == analysis_id).all()
    ]
    return summarize_complaint_patterns(items, batches, claims, min_review_count=min_reviews)


# ==================== PHASE 4: EVIDENCE VAULT ====================
@router.get("/vault", tags=["vault"])
def list_vault_items(
    product_id: Optional[int] = Query(default=None),
    item_type: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_VAULT")
    q = db.query(models.VaultItem).filter(models.VaultItem.owner_id == current_user.id)
    if product_id is not None:
        q = q.filter(models.VaultItem.product_id == product_id)
    if item_type:
        q = q.filter(models.VaultItem.item_type == item_type)
    total = q.count()
    rows = q.order_by(models.VaultItem.created_at.desc(), models.VaultItem.id.desc()).offset(offset).limit(limit).all()

    prod_ids = {r.product_id for r in rows if r.product_id}
    prod_map = {}
    if prod_ids:
        prod_map = {
            p.id: p.name
            for p in db.query(models.Product).filter(models.Product.id.in_(prod_ids)).all()
        }

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "id": r.id,
                "product_id": r.product_id,
                "product_name": prod_map.get(r.product_id) if r.product_id else None,
                "analysis_id": r.analysis_id,
                "item_type": r.item_type,
                "title": r.title,
                "original_filename": r.original_filename,
                "mime_type": r.mime_type,
                "size_bytes": r.size_bytes,
                "sha256_hash": r.sha256_hash,
                "metadata": r.metadata_json or {},
                "is_sample": r.is_sample,
                "has_file": bool(r.stored_path and Path(r.stored_path).exists()),
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }


@router.post("/vault", status_code=201, tags=["vault"])
async def upload_vault_item(
    title: str = Form(...),
    item_type: str = Form(default="invoice"),
    product_id: Optional[int] = Form(default=None),
    analysis_id: Optional[int] = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_VAULT")
    if product_id is not None:
        _get_owned_product(db, product_id, current_user)
    if analysis_id is not None:
        an = _get_owned_analysis(db, analysis_id, current_user)
        product_id = product_id or an.product_id

    orig_name = _sanitize_filename(file.filename or "document.pdf")
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_VAULT_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported vault file type '{ext}'. Allowed: PDF, DOCX, TXT, CSV, JSON, PNG, JPG.",
        )

    try:
        data = await read_upload_limited(file, settings.max_upload_bytes)
    except ValueError as exc:
        if str(exc).startswith("FILE_TOO_LARGE"):
            raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_size_mb} MB limit.") from exc
        raise
    if not data:
        raise HTTPException(status_code=400, detail="File is empty.")
    if not validate_upload_magic(ext, data):
        raise HTTPException(status_code=400, detail=f"File contents do not match '{ext}'.")

    vault_dir = UPLOAD_DIR / "vault"
    vault_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = vault_dir / stored_name
    dest.write_bytes(data)

    # Store safe extension-derived MIME type instead of untrusted client Content-Type
    safe_mime = SAFE_DOWNLOAD_MIME.get(ext, "application/octet-stream")

    item = models.VaultItem(
        owner_id=current_user.id,
        product_id=product_id,
        analysis_id=analysis_id,
        item_type=item_type.strip()[:32] or "other",
        title=title.strip()[:255] or orig_name,
        original_filename=orig_name,
        stored_path=str(dest),
        mime_type=safe_mime,
        size_bytes=len(data),
        sha256_hash=auth.compute_sha256(data),
        metadata_json={"uploaded_at": _utcnow().isoformat()},
        is_sample=False,
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    return {
        "id": item.id,
        "product_id": item.product_id,
        "analysis_id": item.analysis_id,
        "item_type": item.item_type,
        "title": item.title,
        "original_filename": item.original_filename,
        "size_bytes": item.size_bytes,
        "sha256_hash": item.sha256_hash,
        "has_file": True,
        "created_at": item.created_at,
    }


@router.get("/vault/{item_id}/download", tags=["vault"])
def download_vault_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_VAULT")
    item = db.get(models.VaultItem, item_id)
    if item is None or item.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail=f"Vault item #{item_id} not found.")
    if not item.stored_path:
        raise HTTPException(status_code=404, detail="This vault item has no attached binary file.")
    p = Path(item.stored_path).resolve()
    if not p.exists() or UPLOAD_DIR.resolve() not in p.parents:
        raise HTTPException(status_code=404, detail="Stored vault file missing.")
    safe_ext = p.suffix.lower()
    safe_mime = SAFE_DOWNLOAD_MIME.get(safe_ext, "application/octet-stream")
    safe_name = _sanitize_filename(item.original_filename or p.name)
    return FileResponse(
        path=str(p),
        media_type=safe_mime,
        filename=safe_name,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="{safe_name}"',
        },
    )


@router.delete("/vault/{item_id}", tags=["vault"])
def delete_vault_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_VAULT")
    item = db.get(models.VaultItem, item_id)
    if item is None or item.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail=f"Vault item #{item_id} not found.")
    if item.stored_path and not item.is_sample:
        p = Path(item.stored_path).resolve()
        if p.exists() and UPLOAD_DIR.resolve() in p.parents:
            try:
                p.unlink()
            except OSError:
                pass
    db.delete(item)
    db.commit()
    return {"deleted": True, "id": item_id}


# ==================== PHASE 1B: OPTIONAL PRODUCT IMAGE UPLOAD ====================
@router.post("/products/{product_id}/image", status_code=201, tags=["products"])
async def upload_product_image(
    product_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    product = _get_owned_product(db, product_id, current_user)
    orig_name = _sanitize_filename(file.filename or "product.png")
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_PRODUCT_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image type '{ext}'. Allowed: PNG, JPG, JPEG, WEBP.",
        )
    try:
        data = await read_upload_limited(file, MAX_PRODUCT_IMAGE_BYTES)
    except ValueError as exc:
        if str(exc).startswith("FILE_TOO_LARGE"):
            raise HTTPException(status_code=413, detail="Product image exceeds the 5 MB limit.") from exc
        raise
    if not data or not validate_upload_magic(ext, data):
        raise HTTPException(status_code=400, detail="Uploaded file contents do not match an allowed image format.")

    img_dir = UPLOAD_DIR / "product_images"
    img_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = img_dir / stored_name
    dest.write_bytes(data)

    # Served via authenticated owner-checked API endpoint
    rel_url = f"/api/products/{product.id}/image/{stored_name}"
    entry = {
        "url": rel_url,
        "source_url": None,
        "source_title": f"User uploaded ({orig_name})",
        "origin": "user_upload",
    }
    gallery = list(product.gallery_images_json or [])
    gallery.insert(0, entry)
    product.gallery_images_json = gallery[:8]
    product.primary_image_url = rel_url
    product.primary_image_attribution = f"User uploaded ({orig_name})"[:512]
    db.commit()
    return {"primary_image_url": rel_url, "gallery_images": product.gallery_images_json}


@router.get("/products/{product_id}/image/{filename}", tags=["products"])
def get_product_image(
    product_id: int,
    filename: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _get_owned_product(db, product_id, current_user)
    if not _IMAGE_FILENAME_RE.match(filename):
        raise HTTPException(status_code=400, detail="Invalid image filename.")
    img_dir = (UPLOAD_DIR / "product_images").resolve()
    p = (img_dir / filename).resolve()
    if not p.exists() or img_dir not in p.parents:
        raise HTTPException(status_code=404, detail="Product image not found.")
    return FileResponse(
        path=str(p),
        media_type=SAFE_DOWNLOAD_MIME.get(p.suffix.lower(), "application/octet-stream"),
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600"},
    )


# ==================== PHASE 5: ORCHESTRATOR STEPS ====================
@router.get("/analyses/{analysis_id}/steps", tags=["orchestrator"])
def get_analysis_steps(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_flag(db, "FEATURE_ORCHESTRATOR")
    _get_owned_analysis(db, analysis_id, current_user)
    rows = (
        db.query(models.AnalysisStepLog)
        .filter(models.AnalysisStepLog.analysis_id == analysis_id)
        .order_by(models.AnalysisStepLog.id.asc())
        .all()
    )
    return {
        "analysis_id": analysis_id,
        "steps": [
            {
                "id": r.id,
                "step_name": r.step_name,
                "service_group": r.service_group,
                "status": r.status,
                "duration_ms": r.duration_ms,
                "inputs_summary": r.inputs_summary or {},
                "outputs_summary": r.outputs_summary or {},
                "provenance_evidence_ids": r.provenance_evidence_ids or [],
                "error_message": r.error_message,
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }
