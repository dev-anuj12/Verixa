from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import auth, models
from app.config import (
    ALLOWED_UPLOAD_EXTENSIONS,
    DEFAULT_FEATURE_FLAGS,
    SAMPLE_DATA_DIR,
    UPLOAD_DIR,
    settings,
)
from app.database import get_db
from app.engines.comparison import build_comparison_rows, generate_comparison_explanation
from app.engines.complaints import parse_reviews_file, tag_reviews_batch
from app.schemas import (
    AnalysisDetailOut,
    AnalysisListItemOut,
    AnalyzeRequest,
    ClaimOut,
    CompareRequest,
    CompareResponse,
    DashboardStatsOut,
    EvidenceOut,
    SampleInfoOut,
    SettingsResponse,
    SettingsUpdateRequest,
    SourceOut,
    SpecificationOut,
    UploadedFileInfo,
    UploadResponse,
    VerificationResultOut,
    VerifyRerunRequest,
)
from app.services.file_parser import read_upload_limited, validate_upload_magic
from app.services.pdf_report import generate_pdf_report
from app.services.pipeline import run_analysis_pipeline
from app.services.sample_generator import SAMPLES_CATALOG, ensure_sample_files

logger = logging.getLogger("verixa.routes")
router = APIRouter(prefix="/api")

_FILE_ID_RE = re.compile(r"^[0-9a-f]{32}\.(pdf|docx|txt)$")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _sanitize_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._\-\s()]", "_", base).strip()
    return cleaned[:200] or "upload"


def _ev_to_out(ev: models.Evidence, source_map: Dict[int, models.Source]) -> EvidenceOut:
    src = source_map.get(ev.source_id)
    return EvidenceOut(
        id=ev.id,
        source_id=ev.source_id,
        source_title=src.title if src else "Unknown source",
        source_type=src.source_type if src else "unknown",
        reliability_category=src.reliability_category if src else "Unknown",
        page=ev.page,
        url=ev.url,
        snippet=ev.snippet,
        verified_in_source=ev.verified_in_source,
    )


def _analysis_to_list_item(a: models.AnalysisHistory, product: models.Product, sources_count: int) -> AnalysisListItemOut:
    return AnalysisListItemOut(
        id=a.id,
        product_id=product.id,
        product_name=product.name,
        brand=product.brand,
        model_number=product.model_number,
        category=product.category,
        primary_image_url=product.primary_image_url,
        price_display=product.price_display,
        status=a.status,
        mode=a.mode,
        is_sample=a.is_sample,
        completeness_pct=a.completeness_pct,
        supported_claims_count=a.supported_claims_count,
        contradicted_claims_count=a.contradicted_claims_count,
        unverified_claims_count=a.unverified_claims_count,
        conflicts_count=a.conflicts_count,
        missing_fields_count=a.missing_fields_count,
        sources_count=sources_count,
        created_at=a.created_at,
        completed_at=a.completed_at,
    )


def _build_analysis_detail(
    db: Session,
    analysis_id: int,
    owner_id: Optional[int] = None,
) -> AnalysisDetailOut:
    a = db.get(models.AnalysisHistory, analysis_id)
    if a is None or (owner_id is not None and a.owner_id != owner_id):
        raise HTTPException(status_code=404, detail=f"Analysis #{analysis_id} not found.")
    product = db.get(models.Product, a.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Associated product not found.")

    sources = (
        db.query(models.Source)
        .filter(models.Source.analysis_id == analysis_id)
        .order_by(models.Source.id.asc())
        .all()
    )
    source_map = {s.id: s for s in sources}
    evidence_rows = db.query(models.Evidence).filter(models.Evidence.analysis_id == analysis_id).all()
    ev_map = {e.id: _ev_to_out(e, source_map) for e in evidence_rows}

    specs = (
        db.query(models.Specification)
        .filter(models.Specification.analysis_id == analysis_id)
        .order_by(models.Specification.field_key.asc(), models.Specification.id.asc())
        .all()
    )
    claims = (
        db.query(models.Claim)
        .filter(models.Claim.analysis_id == analysis_id)
        .order_by(models.Claim.id.asc())
        .all()
    )
    vrs = (
        db.query(models.VerificationResult)
        .filter(models.VerificationResult.analysis_id == analysis_id)
        .order_by(models.VerificationResult.result_type.asc(), models.VerificationResult.field_key.asc())
        .all()
    )

    from app.services.product_report_service import build_provenance_layers

    detail_out = AnalysisDetailOut(
        id=a.id,
        product_id=product.id,
        product_name=product.name,
        brand=product.brand,
        model_number=product.model_number,
        category=product.category,
        primary_image_url=product.primary_image_url,
        primary_image_attribution=product.primary_image_attribution,
        gallery_images=[
            g for g in (product.gallery_images_json or []) if isinstance(g, dict) and g.get("url")
        ],
        price_display=product.price_display,
        colour=product.colour,
        region_variant=product.region_variant,
        status=a.status,
        mode=a.mode,
        is_sample=a.is_sample,
        progress_message=a.progress_message,
        error_message=a.error_message,
        freshness_threshold_days=a.freshness_threshold_days,
        completeness_pct=a.completeness_pct,
        supported_claims_count=a.supported_claims_count,
        contradicted_claims_count=a.contradicted_claims_count,
        unverified_claims_count=a.unverified_claims_count,
        conflicts_count=a.conflicts_count,
        missing_fields_count=a.missing_fields_count,
        dropped_ungrounded_count=a.dropped_ungrounded_count,
        explanation_text=a.explanation_text,
        recommendations=a.recommendations_json or [],
        summary=a.summary_json or {},
        sources=[
            SourceOut(
                id=s.id,
                source_type=s.source_type,
                title=s.title,
                filename=s.filename,
                url=s.url,
                is_sample=s.is_sample,
                fetch_status=s.fetch_status,
                fetch_error=s.fetch_error,
                published_date=s.published_date,
                published_date_snippet=s.published_date_snippet,
                reliability_category=s.reliability_category,
                reliability_factors=s.reliability_factors or [],
                reliability_reason=s.reliability_reason,
                freshness_status=s.freshness_status,
                freshness_age_days=s.freshness_age_days,
                freshness_reason=s.freshness_reason,
                extracted_model_number=s.extracted_model_number,
            )
            for s in sources
        ],
        specifications=[
            SpecificationOut(
                id=sp.id,
                source_id=sp.source_id,
                source_title=source_map[sp.source_id].title if sp.source_id in source_map else "Unknown",
                field_key=sp.field_key,
                raw_value=sp.raw_value,
                normalized_value=sp.normalized_value,
                numeric_value=sp.numeric_value,
                unit=sp.unit,
                model_variant=sp.model_variant,
                evidence=ev_map[sp.evidence_id],
            )
            for sp in specs
            if sp.evidence_id in ev_map
        ],
        verification_results=[
            VerificationResultOut(
                id=vr.id,
                result_type=vr.result_type,
                field_key=vr.field_key,
                label=vr.label,
                status=vr.status,
                consensus_value=vr.consensus_value,
                reason=vr.reason,
                details_json=vr.details_json,
                evidence=[ev_map[eid] for eid in (vr.evidence_ids or []) if eid in ev_map],
            )
            for vr in vrs
        ],
        claims=[
            ClaimOut(
                id=cl.id,
                source_id=cl.source_id,
                source_title=source_map[cl.source_id].title if cl.source_id in source_map else "Unknown",
                claim_text=cl.claim_text,
                claim_type=cl.claim_type,
                status=cl.status,
                reason=cl.reason,
                evidence=ev_map[cl.evidence_id],
                supporting_evidence=[ev_map[eid] for eid in (cl.supporting_evidence_ids or []) if eid in ev_map],
                contradicting_evidence=[ev_map[eid] for eid in (cl.contradicting_evidence_ids or []) if eid in ev_map],
            )
            for cl in claims
            if cl.evidence_id in ev_map
        ],
        created_at=a.created_at,
        started_at=a.started_at,
        completed_at=a.completed_at,
    )
    detail_out.provenance_layers = build_provenance_layers(detail_out)
    return detail_out


# ----------------- Upload -----------------
@router.post("/upload", response_model=UploadResponse, tags=["ingestion"])
async def upload_files(
    files: List[UploadFile] = File(...),
    current_user: models.User = Depends(auth.get_current_user),
):
    if not files:
        raise HTTPException(status_code=400, detail="At least one file must be uploaded.")
    if len(files) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 files allowed per upload request.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    uploaded: List[UploadedFileInfo] = []

    for f in files:
        orig_name = _sanitize_filename(f.filename or "document.txt")
        ext = Path(orig_name).suffix.lower()
        if ext not in ALLOWED_UPLOAD_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type '{ext}' for '{orig_name}'. Allowed: PDF, DOCX, TXT.",
            )

        try:
            data = await read_upload_limited(f, settings.max_upload_bytes)
        except ValueError as exc:
            if str(exc).startswith("FILE_TOO_LARGE"):
                raise HTTPException(
                    status_code=413,
                    detail=f"File '{orig_name}' exceeds the {settings.max_upload_size_mb} MB limit.",
                ) from exc
            raise
        if len(data) == 0:
            raise HTTPException(status_code=400, detail=f"File '{orig_name}' is empty.")
        if not validate_upload_magic(ext, data):
            raise HTTPException(
                status_code=400,
                detail=f"File '{orig_name}' contents do not match its '{ext}' extension.",
            )

        file_id = f"{uuid.uuid4().hex}{ext}"
        dest = UPLOAD_DIR / file_id
        dest.write_bytes(data)

        sha = auth.compute_sha256(data)
        mime = (f.content_type or "application/octet-stream")[:120]
        # Sidecar preserves original filename + owner id + sha256 + mime
        (UPLOAD_DIR / f"{file_id}.name").write_text(orig_name, encoding="utf-8")
        (UPLOAD_DIR / f"{file_id}.owner").write_text(str(current_user.id), encoding="utf-8")

        uploaded.append(
            UploadedFileInfo(
                file_id=file_id,
                filename=orig_name,
                source_type=ext.lstrip("."),
                size_bytes=len(data),
                stored_path=str(dest),
                sha256_hash=sha,
                mime_type=mime,
            )
        )

    return UploadResponse(files=uploaded)


# ----------------- Analyze -----------------
@router.post("/analyze", response_model=AnalysisDetailOut, status_code=202, tags=["verification"])
def start_analysis(
    payload: AnalyzeRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    urls = [u.strip() for u in payload.urls if u and u.strip()]
    if not urls and not payload.uploaded_file_ids and not payload.manual_texts:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one source (URL, uploaded file, or manual text).",
        )

    resolved_files: List[tuple[str, str, Path, str, int]] = []
    for fid in payload.uploaded_file_ids:
        if not _FILE_ID_RE.match(fid):
            raise HTTPException(status_code=400, detail=f"Invalid uploaded file id '{fid}'.")
        p = (UPLOAD_DIR / fid).resolve()
        if not p.exists() or UPLOAD_DIR.resolve() not in p.parents:
            raise HTTPException(status_code=404, detail=f"Uploaded file '{fid}' not found.")
        owner_sidecar = UPLOAD_DIR / f"{fid}.owner"
        if owner_sidecar.exists() and owner_sidecar.read_text(encoding="utf-8").strip() != str(current_user.id):
            raise HTTPException(status_code=404, detail=f"Uploaded file '{fid}' not found.")
        meta_path = UPLOAD_DIR / f"{fid}.name"
        orig_name = meta_path.read_text(encoding="utf-8").strip() if meta_path.exists() else fid
        raw_bytes = p.read_bytes()
        resolved_files.append((fid, orig_name, p, auth.compute_sha256(raw_bytes), len(raw_bytes)))

    product = models.Product(
        owner_id=current_user.id,
        name=payload.product_name,
        brand=payload.brand.strip() if payload.brand else None,
        model_number=payload.model_number.strip() if payload.model_number else None,
        category=payload.category,
        is_sample=payload.is_sample,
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
        is_sample=payload.is_sample,
        progress_message="Queued for verification...",
        freshness_threshold_days=threshold,
    )
    db.add(analysis)
    db.flush()

    now = _utcnow()
    for _fid, orig_name, path, sha, sz in resolved_files:
        db.add(
            models.Source(
                product_id=product.id,
                analysis_id=analysis.id,
                source_type=path.suffix.lower().lstrip("."),
                title=orig_name[:255],
                filename=orig_name[:255],
                stored_path=str(path),
                sha256_hash=sha,
                size_bytes=sz,
                uploaded_at=now,
                is_sample=payload.is_sample,
                fetch_status="pending",
            )
        )

    for url in urls:
        db.add(
            models.Source(
                product_id=product.id,
                analysis_id=analysis.id,
                source_type="url",
                title=url[:255],
                url=url[:1024],
                is_sample=payload.is_sample,
                fetch_status="pending",
            )
        )

    for mt in payload.manual_texts:
        db.add(
            models.Source(
                product_id=product.id,
                analysis_id=analysis.id,
                source_type="manual",
                title=(mt.title or "Manual text")[:255],
                raw_text=mt.text,
                published_date=mt.published_date[:10] if mt.published_date else None,
                is_sample=payload.is_sample,
                fetch_status="pending",
            )
        )

    db.commit()
    background_tasks.add_task(run_analysis_pipeline, analysis.id, False)
    return _build_analysis_detail(db, analysis.id, current_user.id)


# ----------------- Re-run Verify -----------------
@router.post("/verify", response_model=AnalysisDetailOut, status_code=202, tags=["verification"])
def rerun_verification(
    payload: VerifyRerunRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    analysis = db.get(models.AnalysisHistory, payload.analysis_id)
    if analysis is None or analysis.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail=f"Analysis #{payload.analysis_id} not found.")
    analysis.status = "queued"
    analysis.progress_message = "Queued for re-verification..."
    analysis.error_message = None
    db.commit()

    background_tasks.add_task(run_analysis_pipeline, analysis.id, True)
    return _build_analysis_detail(db, analysis.id, current_user.id)


# ----------------- History -----------------
@router.get("/history", response_model=List[AnalysisListItemOut], tags=["history"])
def list_history(
    response: Response,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    base_q = (
        db.query(models.AnalysisHistory, models.Product)
        .join(models.Product, models.AnalysisHistory.product_id == models.Product.id)
        .filter(models.AnalysisHistory.owner_id == current_user.id)
    )
    total = base_q.count()
    response.headers["X-Total-Count"] = str(total)
    rows = (
        base_q.order_by(models.AnalysisHistory.created_at.desc(), models.AnalysisHistory.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    if not rows:
        return []
    ids = [a.id for a, _ in rows]
    counts = dict(
        db.query(models.Source.analysis_id, func.count(models.Source.id))
        .filter(models.Source.analysis_id.in_(ids))
        .group_by(models.Source.analysis_id)
        .all()
    )
    return [_analysis_to_list_item(a, p, counts.get(a.id, 0)) for a, p in rows]


@router.get("/history/{analysis_id}", response_model=AnalysisDetailOut, tags=["history"])
def get_history_detail(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    return _build_analysis_detail(db, analysis_id, current_user.id)


@router.delete("/history/{analysis_id}", tags=["history"])
def delete_history_item(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    analysis = db.get(models.AnalysisHistory, analysis_id)
    if analysis is None or analysis.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail=f"Analysis #{analysis_id} not found.")

    sources = db.query(models.Source).filter(models.Source.analysis_id == analysis_id).all()
    for s in sources:
        if s.stored_path and not s.is_sample:
            p = Path(s.stored_path)
            if p.exists() and UPLOAD_DIR.resolve() in p.resolve().parents:
                try:
                    p.unlink()
                    for suffix in (".name", ".owner"):
                        sc = p.with_name(p.name + suffix)
                        if sc.exists():
                            sc.unlink()
                except OSError:
                    pass

    product_id = analysis.product_id
    db.delete(analysis)
    db.flush()

    remaining = db.query(models.AnalysisHistory).filter(models.AnalysisHistory.product_id == product_id).count()
    if remaining == 0:
        prod = db.get(models.Product, product_id)
        if prod is not None:
            db.delete(prod)
    db.commit()
    return {"deleted": True, "id": analysis_id}


# ----------------- PDF Report (auto-saves copy to Evidence Vault) -----------------
@router.get("/report/{analysis_id}", tags=["reports"])
def download_pdf_report(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    detail = _build_analysis_detail(db, analysis_id, current_user.id)
    if detail.status != "complete":
        raise HTTPException(
            status_code=409,
            detail=f"Cannot generate PDF while analysis status is '{detail.status}'. Wait until complete.",
        )
    pdf_bytes = generate_pdf_report(detail)
    safe_slug = re.sub(r"[^A-Za-z0-9]+", "_", detail.product_name).strip("_").lower() or "product"
    filename = f"verixa_report_{safe_slug}_{detail.id}.pdf"

    # Auto-save report PDF to Evidence Vault once if enabled
    app_settings = db.get(models.AppSettings, 1)
    flags = dict(DEFAULT_FEATURE_FLAGS)
    if app_settings and app_settings.feature_flags_json:
        flags.update(app_settings.feature_flags_json)
    if flags.get("FEATURE_VAULT", True):
        existing_vault = (
            db.query(models.VaultItem)
            .filter(
                models.VaultItem.owner_id == current_user.id,
                models.VaultItem.analysis_id == analysis_id,
                models.VaultItem.item_type == "report_pdf",
            )
            .first()
        )
        if existing_vault is None:
            vault_dir = UPLOAD_DIR / "vault"
            vault_dir.mkdir(parents=True, exist_ok=True)
            dest = vault_dir / f"{uuid.uuid4().hex}.pdf"
            dest.write_bytes(pdf_bytes)
            db.add(
                models.VaultItem(
                    owner_id=current_user.id,
                    product_id=detail.product_id,
                    analysis_id=analysis_id,
                    item_type="report_pdf",
                    title=f"Verification Report — {detail.product_name}",
                    original_filename=filename,
                    stored_path=str(dest),
                    mime_type="application/pdf",
                    size_bytes=len(pdf_bytes),
                    sha256_hash=auth.compute_sha256(pdf_bytes),
                    is_sample=detail.is_sample,
                )
            )
            db.commit()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ----------------- Compare -----------------
@router.post("/compare", response_model=CompareResponse, tags=["compare"])
def compare_products(
    payload: CompareRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    products_payload: List[Dict[str, Any]] = []
    for aid in payload.analysis_ids:
        detail = _build_analysis_detail(db, aid, current_user.id)
        if detail.status != "complete":
            raise HTTPException(
                status_code=409,
                detail=f"Analysis #{aid} ('{detail.product_name}') is not complete yet (status: {detail.status}).",
            )
        spec_summary: Dict[str, Dict[str, Any]] = {}
        for vr in detail.verification_results:
            if vr.result_type == "spec_check":
                spec_summary[vr.field_key] = {
                    "value": vr.consensus_value,
                    "status": vr.status,
                }
        products_payload.append({
            "analysis_id": detail.id,
            "product_id": detail.product_id,
            "product_name": detail.product_name,
            "brand": detail.brand,
            "model_number": detail.model_number,
            "category": detail.category,
            "is_sample": detail.is_sample,
            "mode": detail.mode,
            "completeness_pct": detail.completeness_pct,
            "conflicts_count": detail.conflicts_count,
            "supported_claims_count": detail.supported_claims_count,
            "contradicted_claims_count": detail.contradicted_claims_count,
            "unverified_claims_count": detail.unverified_claims_count,
            "missing_fields_count": detail.missing_fields_count,
            "spec_summary": spec_summary,
        })

    rows = build_comparison_rows(products_payload)
    explanation, mode_used = generate_comparison_explanation(products_payload, rows)
    public_products = [{k: v for k, v in p.items() if k != "spec_summary"} for p in products_payload]

    comp = models.Comparison(
        owner_id=current_user.id,
        analysis_ids=payload.analysis_ids,
        parameters_json={"products": public_products, "rows": rows},
        explanation_text=explanation,
        mode=mode_used,
    )
    db.add(comp)
    db.commit()
    db.refresh(comp)

    return CompareResponse(
        id=comp.id,
        mode=mode_used,
        products=public_products,
        rows=rows,
        explanation_text=explanation,
        created_at=comp.created_at,
    )


# ----------------- Dashboard Stats -----------------
@router.get("/dashboard/stats", response_model=DashboardStatsOut, tags=["dashboard"])
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    all_analyses = (
        db.query(models.AnalysisHistory, models.Product)
        .join(models.Product, models.AnalysisHistory.product_id == models.Product.id)
        .filter(models.AnalysisHistory.owner_id == current_user.id)
        .order_by(models.AnalysisHistory.created_at.desc(), models.AnalysisHistory.id.desc())
        .all()
    )

    completed = [(a, p) for a, p in all_analyses if a.status == "complete"]
    supported = sum(a.supported_claims_count for a, _ in completed)
    contradicted = sum(a.contradicted_claims_count for a, _ in completed)
    unverified = sum(a.unverified_claims_count for a, _ in completed)
    conflicts = sum(a.conflicts_count for a, _ in completed)
    missing = sum(a.missing_fields_count for a, _ in completed)

    owned_ids = [a.id for a, _ in all_analyses]
    vr_map: Dict[str, int] = {}
    if owned_ids:
        vr_rows = (
            db.query(models.VerificationResult.status, func.count(models.VerificationResult.id))
            .filter(models.VerificationResult.analysis_id.in_(owned_ids))
            .group_by(models.VerificationResult.status)
            .all()
        )
        vr_map = {st: cnt for st, cnt in vr_rows}

    status_breakdown = [
        {"name": "Consistent", "value": vr_map.get("CONSISTENT", 0), "color": "#16A34A"},
        {"name": "Conflicting", "value": vr_map.get("CONFLICTING", 0), "color": "#DC2626"},
        {"name": "Incomplete", "value": vr_map.get("INCOMPLETE", 0) + vr_map.get("SINGLE_SOURCE", 0), "color": "#D97706"},
        {"name": "Missing", "value": vr_map.get("MISSING", 0), "color": "#64748B"},
        {"name": "Diff Variant", "value": vr_map.get("DIFFERENT_VARIANT", 0), "color": "#2563EB"},
    ]

    claim_breakdown = [
        {"name": "Supported", "value": supported, "color": "#16A34A"},
        {"name": "Contradicted", "value": contradicted, "color": "#DC2626"},
        {"name": "Unverified", "value": unverified, "color": "#D97706"},
    ]

    recent_slice = all_analyses[:6]
    recent_ids = [a.id for a, _ in recent_slice]
    src_counts: Dict[int, int] = {}
    if recent_ids:
        src_counts = dict(
            db.query(models.Source.analysis_id, func.count(models.Source.id))
            .filter(models.Source.analysis_id.in_(recent_ids))
            .group_by(models.Source.analysis_id)
            .all()
        )

    return DashboardStatsOut(
        products_analyzed=len(all_analyses),
        completed_analyses=len(completed),
        supported_claims=supported,
        contradicted_claims=contradicted,
        unverified_claims=unverified,
        conflicts_found=conflicts,
        missing_fields=missing,
        status_breakdown=status_breakdown,
        claim_breakdown=claim_breakdown,
        recent_analyses=[_analysis_to_list_item(a, p, src_counts.get(a.id, 0)) for a, p in recent_slice],
        mode="gemini" if settings.has_gemini_key else "local_demo",
    )


# ----------------- Samples -----------------
@router.get("/samples", response_model=List[SampleInfoOut], tags=["samples"])
def list_samples():
    ensure_sample_files()
    return [SampleInfoOut(**item) for item in SAMPLES_CATALOG]


@router.post("/samples/load", response_model=List[AnalysisDetailOut], tags=["samples"])
def load_sample_data(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    """Generate real sample PDF/DOCX/TXT/CSV files and run the REAL verification pipeline."""
    ensure_sample_files()
    results: List[AnalysisDetailOut] = []

    app_settings = db.get(models.AppSettings, 1)
    threshold = app_settings.freshness_threshold_days if app_settings else settings.default_freshness_days
    flags = dict(DEFAULT_FEATURE_FLAGS)
    if app_settings and app_settings.feature_flags_json:
        flags.update(app_settings.feature_flags_json)

    for item in SAMPLES_CATALOG:
        product = models.Product(
            owner_id=current_user.id,
            name=str(item["product_name"]),
            brand=str(item["brand"]),
            model_number=str(item["model_number"]),
            category=str(item["category"]),
            is_sample=True,
        )
        db.add(product)
        db.flush()

        analysis = models.AnalysisHistory(
            owner_id=current_user.id,
            product_id=product.id,
            status="queued",
            mode="gemini" if settings.has_gemini_key else "local_demo",
            is_sample=True,
            progress_message="Loading sample files...",
            freshness_threshold_days=threshold,
        )
        db.add(analysis)
        db.flush()

        for fname in item["files"]:  # type: ignore[union-attr]
            fpath = SAMPLE_DATA_DIR / str(fname)
            if not fpath.exists():
                continue
            db.add(
                models.Source(
                    product_id=product.id,
                    analysis_id=analysis.id,
                    source_type=fpath.suffix.lower().lstrip("."),
                    title=str(fname),
                    filename=str(fname),
                    stored_path=str(fpath),
                    is_sample=True,
                    fetch_status="pending",
                )
            )
        db.commit()

        run_analysis_pipeline(analysis.id, is_rerun=False)
        db.expire_all()

        # For Aero 14: also seed a second dated snapshot (warranty changed, claim removed) & 36-row reviews CSV
        if item["sample_id"] == "aero-14":
            v2_file = SAMPLE_DATA_DIR / "aero_14_v2_snapshot_manufacturer.txt"
            if v2_file.exists() and flags.get("FEATURE_LEDGER", True):
                snap_analysis = models.AnalysisHistory(
                    owner_id=current_user.id,
                    product_id=product.id,
                    status="queued",
                    mode="gemini" if settings.has_gemini_key else "local_demo",
                    is_sample=True,
                    progress_message="Loading Snapshot #2...",
                    freshness_threshold_days=threshold,
                )
                db.add(snap_analysis)
                db.flush()
                db.add(
                    models.Source(
                        product_id=product.id,
                        analysis_id=snap_analysis.id,
                        source_type="txt",
                        title="aero_14_v2_snapshot_manufacturer.txt",
                        filename="aero_14_v2_snapshot_manufacturer.txt",
                        stored_path=str(v2_file),
                        is_sample=True,
                        fetch_status="pending",
                    )
                )
                db.commit()
                run_analysis_pipeline(snap_analysis.id, is_rerun=False)
                db.expire_all()

            rev_file = SAMPLE_DATA_DIR / "aero_14_reviews.csv"
            if rev_file.exists() and flags.get("FEATURE_COMPLAINTS", True):
                parsed_revs = parse_reviews_file(rev_file.name, rev_file.read_bytes())
                if parsed_revs:
                    tags_map = tag_reviews_batch(parsed_revs, prefer_gemini=False)
                    dates = [r.review_date[:10] for r in parsed_revs if r.review_date]
                    batch = models.ReviewBatch(
                        owner_id=current_user.id,
                        product_id=product.id,
                        analysis_id=analysis.id,
                        source_label="Sample customer reviews (aero_14_reviews.csv)",
                        source_filename=rev_file.name,
                        review_count=len(parsed_revs),
                        date_min=min(dates) if dates else None,
                        date_max=max(dates) if dates else None,
                        is_sample=True,
                    )
                    db.add(batch)
                    db.flush()
                    for r in parsed_revs:
                        db.add(
                            models.ReviewItem(
                                batch_id=batch.id,
                                analysis_id=analysis.id,
                                review_ref=r.review_ref[:64],
                                review_date=r.review_date,
                                rating=r.rating,
                                review_text=r.review_text,
                                categories_json=tags_map.get(r.review_ref, ["other"]),
                                excerpt=r.review_text[:240].strip(),
                            )
                        )
                    db.commit()

        results.append(_build_analysis_detail(db, analysis.id, current_user.id))

    return results


# ----------------- Settings -----------------
@router.get("/settings", response_model=SettingsResponse, tags=["settings"])
def get_settings(db: Session = Depends(get_db)):
    row = db.get(models.AppSettings, 1)
    if row is None:
        row = models.AppSettings(
            id=1,
            freshness_threshold_days=settings.default_freshness_days,
            min_review_count=settings.default_min_review_count,
            feature_flags_json=dict(DEFAULT_FEATURE_FLAGS),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    flags = dict(DEFAULT_FEATURE_FLAGS)
    if row.feature_flags_json:
        flags.update(row.feature_flags_json)
    return SettingsResponse(
        freshness_threshold_days=row.freshness_threshold_days,
        min_review_count=row.min_review_count or settings.default_min_review_count,
        feature_flags=flags,
        mode="gemini" if settings.has_gemini_key else "local_demo",
        gemini_configured=settings.has_gemini_key,
        gemini_model=settings.gemini_model,
        updated_at=row.updated_at,
    )


@router.put("/settings", response_model=SettingsResponse, tags=["settings"])
def update_settings(
    payload: SettingsUpdateRequest,
    db: Session = Depends(get_db),
    _current_user: models.User = Depends(auth.get_current_user),
):
    row = db.get(models.AppSettings, 1)
    if row is None:
        row = models.AppSettings(
            id=1,
            freshness_threshold_days=payload.freshness_threshold_days or settings.default_freshness_days,
            min_review_count=payload.min_review_count or settings.default_min_review_count,
            feature_flags_json=dict(DEFAULT_FEATURE_FLAGS),
        )
        db.add(row)
    else:
        if payload.freshness_threshold_days is not None:
            row.freshness_threshold_days = payload.freshness_threshold_days
        if payload.min_review_count is not None:
            row.min_review_count = payload.min_review_count
        if payload.feature_flags is not None:
            merged = dict(DEFAULT_FEATURE_FLAGS)
            if row.feature_flags_json:
                merged.update(row.feature_flags_json)
            for k, v in payload.feature_flags.items():
                if k in DEFAULT_FEATURE_FLAGS:
                    merged[k] = bool(v)
            row.feature_flags_json = merged
    db.commit()
    db.refresh(row)
    return get_settings(db)
