from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from sqlalchemy.orm import Session

from app import models
from app.auth import compute_sha256
from app.config import DEFAULT_FEATURE_FLAGS, settings
from app.database import SessionLocal
from app.engines.certifications import (
    BISPublicPortalUnavailableAdapter,
    extract_certifications_from_text,
)
from app.engines.claims import ClaimInput, SourceCorpusItem, verify_claim
from app.engines.conditions import detect_purchase_conditions
from app.engines.conflicts import SpecObservation, build_spec_observation, detect_conflicts
from app.engines.explanation import generate_consumer_explanation, generate_recommendations
from app.engines.extraction import extract_and_validate_source
from app.engines.freshness import evaluate_freshness
from app.engines.identity import (
    evaluate_source_identity,
    extract_source_identity,
)
from app.engines.ledger import (
    build_identity_fingerprint,
    compute_listing_text_hash,
    diff_snapshots,
)
from app.engines.missing_info import evaluate_missing_info
from app.engines.normalization import normalize_field_value, normalize_model_number
from app.engines.reliability import classify_source_reliability
from app.services.file_parser import parse_file
from app.services.orchestrator import AnalysisOrchestrator
from app.services.url_fetcher import URLFetchError, UnsafeURLError, fetch_url_safely

logger = logging.getLogger("verixa.pipeline")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _get_app_settings(db: Session) -> tuple[int, Dict[str, bool], int]:
    row = db.get(models.AppSettings, 1)
    flags = dict(DEFAULT_FEATURE_FLAGS)
    threshold = settings.default_freshness_days
    min_reviews = settings.default_min_review_count
    if row is not None:
        if row.freshness_threshold_days > 0:
            threshold = row.freshness_threshold_days
        if row.min_review_count and row.min_review_count > 0:
            min_reviews = row.min_review_count
        if row.feature_flags_json:
            flags.update(row.feature_flags_json)
    return threshold, flags, min_reviews


def _clear_derived_results(db: Session, analysis_id: int) -> None:
    """Clear extracted & computed findings before re-running verification on existing sources."""
    db.query(models.AnalysisStepLog).filter(models.AnalysisStepLog.analysis_id == analysis_id).delete(synchronize_session=False)
    db.query(models.CertificationCheck).filter(models.CertificationCheck.analysis_id == analysis_id).delete(synchronize_session=False)
    db.query(models.PurchaseCondition).filter(models.PurchaseCondition.analysis_id == analysis_id).delete(synchronize_session=False)
    db.query(models.ProductIdentityCheck).filter(models.ProductIdentityCheck.analysis_id == analysis_id).delete(synchronize_session=False)
    db.query(models.VerificationResult).filter(models.VerificationResult.analysis_id == analysis_id).delete(synchronize_session=False)
    db.query(models.Claim).filter(models.Claim.analysis_id == analysis_id).delete(synchronize_session=False)
    db.query(models.Specification).filter(models.Specification.analysis_id == analysis_id).delete(synchronize_session=False)
    db.query(models.Evidence).filter(models.Evidence.analysis_id == analysis_id).delete(synchronize_session=False)
    db.flush()


def run_analysis_pipeline(
    analysis_id: int,
    is_rerun: bool = False,
    injected_step_failure: Optional[str] = None,
) -> None:
    """
    Execute the complete VERIXA v1+v2 verification pipeline via AnalysisOrchestrator:
    queued -> collecting -> extracting -> verifying -> complete | failed
    """
    db = SessionLocal()
    try:
        analysis = db.get(models.AnalysisHistory, analysis_id)
        if analysis is None:
            logger.error("Analysis %s not found.", analysis_id)
            return
        product = db.get(models.Product, analysis.product_id)
        if product is None:
            analysis.status = "failed"
            analysis.error_message = "Associated product record missing."
            db.commit()
            return

        owner_id = analysis.owner_id or product.owner_id
        threshold_days, flags, _min_reviews = _get_app_settings(db)
        orchestrator = AnalysisOrchestrator(db, analysis_id)

        analysis.freshness_threshold_days = threshold_days
        analysis.started_at = _utcnow()
        analysis.error_message = None
        analysis.status = "collecting"
        analysis.progress_message = "Collecting and parsing submitted sources..."
        db.commit()

        if is_rerun:
            _clear_derived_results(db, analysis_id)
            db.commit()

        sources: List[models.Source] = (
            db.query(models.Source)
            .filter(models.Source.analysis_id == analysis_id)
            .order_by(models.Source.id.asc())
            .all()
        )

        if not sources:
            analysis.status = "failed"
            analysis.error_message = "No sources provided for verification."
            analysis.progress_message = "Failed: no sources."
            db.commit()
            return

        # --- STAGE 1: Source collection & parsing ---
        successful_sources: List[models.Source] = []
        collected_gallery: List[Dict[str, str]] = []

        def _collect_step() -> Dict[str, Any]:
            seen_img_urls: Set[str] = set()
            for src in sources:
                if is_rerun and src.fetch_status == "ok" and src.raw_text:
                    successful_sources.append(src)
                    continue
                try:
                    if src.source_type in ("pdf", "docx", "txt"):
                        if not src.stored_path:
                            raise ValueError("Uploaded file path missing.")
                        p = Path(src.stored_path)
                        if not p.exists():
                            raise ValueError(f"Source file not found on disk: {p.name}")
                        if not src.sha256_hash:
                            raw_bytes = p.read_bytes()
                            src.sha256_hash = compute_sha256(raw_bytes)
                            src.size_bytes = len(raw_bytes)
                        parsed = parse_file(p)
                        src.raw_text = parsed.raw_text
                        src.pages_json = parsed.to_pages_json()
                        if not src.title or src.title == src.filename:
                            src.title = (src.filename or parsed.title)[:255]
                        src.fetch_status = "ok"
                        src.fetch_error = None
                        successful_sources.append(src)

                    elif src.source_type == "url":
                        if not src.url:
                            raise ValueError("URL missing.")
                        fetched = fetch_url_safely(src.url)
                        src.raw_text = fetched.raw_text
                        src.pages_json = [{"page": 1, "text": fetched.raw_text}]
                        src.title = fetched.title[:255]
                        if fetched.published_date_meta:
                            src.published_date = fetched.published_date_meta[:10]
                        src.sha256_hash = compute_sha256(fetched.raw_text.encode("utf-8"))
                        src.fetch_status = "ok"
                        src.fetch_error = None
                        for img in fetched.gallery_images:
                            if img["url"] not in seen_img_urls and len(collected_gallery) < 6:
                                seen_img_urls.add(img["url"])
                                collected_gallery.append(img)
                        successful_sources.append(src)

                    elif src.source_type == "manual":
                        if not src.raw_text or not src.raw_text.strip():
                            raise ValueError("Manual text is empty.")
                        src.raw_text = src.raw_text.strip()
                        src.pages_json = [{"page": 1, "text": src.raw_text}]
                        src.sha256_hash = compute_sha256(src.raw_text.encode("utf-8"))
                        src.fetch_status = "ok"
                        src.fetch_error = None
                        successful_sources.append(src)
                    else:
                        raise ValueError(f"Unsupported source type: {src.source_type}")

                except (UnsafeURLError, URLFetchError, ValueError) as exc:
                    src.fetch_status = "failed"
                    src.fetch_error = str(exc)
                    src.raw_text = None
                    logger.warning("Source %s (%s) failed: %s", src.id, src.title, exc)
                except Exception as exc:
                    src.fetch_status = "failed"
                    src.fetch_error = f"Failed to process source: {exc}"
                    src.raw_text = None
                    logger.exception("Unexpected error processing source %s", src.id)
            return {
                "submitted": len(sources),
                "successful": len(successful_sources),
                "failed": len(sources) - len(successful_sources),
            }

        orchestrator.run_step(
            "source_collection",
            "Evidence Verification",
            True,
            _collect_step,
            {"source_count": len(sources)},
        )
        db.commit()

        if not successful_sources:
            analysis.status = "failed"
            analysis.error_message = "All submitted sources failed to load or parse. Check per-source errors."
            analysis.progress_message = "Failed: zero readable sources."
            analysis.completed_at = _utcnow()
            db.commit()
            return

        # Persist extracted safe product images (never overwrite a user-uploaded product image)
        if collected_gallery:
            existing_gallery = list(product.gallery_images_json or [])
            seen = {str(g.get("url")) for g in existing_gallery if isinstance(g, dict)}
            for g in collected_gallery:
                if g["url"] not in seen and len(existing_gallery) < 8:
                    existing_gallery.append(g)
                    seen.add(g["url"])
            product.gallery_images_json = existing_gallery
            if not product.primary_image_url:
                product.primary_image_url = collected_gallery[0]["url"]
                origin = collected_gallery[0].get("origin", "og:image")
                src_t = collected_gallery[0].get("source_title", "Submitted URL")
                product.primary_image_attribution = f"{src_t} ({origin})"[:512]
            db.commit()

        # --- STAGE 2: Extraction + verbatim evidence guard ---
        analysis.status = "extracting"
        analysis.progress_message = f"Extracting structured specs and claims from {len(successful_sources)} source(s)..."
        db.commit()

        mode_used = "gemini" if settings.has_gemini_key else "local_demo"
        dropped_total = 0
        observations: List[SpecObservation] = []
        claim_records: List[tuple[models.Claim, ClaimInput]] = []
        corpus: List[SourceCorpusItem] = []
        extraction_ev_ids: List[int] = []

        def _extract_step() -> Dict[str, Any]:
            nonlocal mode_used, dropped_total
            spec_cnt = 0
            claim_cnt = 0
            for src in successful_sources:
                raw_text = src.raw_text or ""
                rel = classify_source_reliability(
                    source_type=src.source_type,
                    title=src.title,
                    filename=src.filename,
                    url=src.url,
                    raw_text=raw_text,
                    product_brand=product.brand,
                )
                src.reliability_category = rel.category
                src.reliability_factors = rel.factors
                src.reliability_reason = rel.reason

                extracted = extract_and_validate_source(
                    raw_text=raw_text,
                    pages_json=src.pages_json,
                    prefer_gemini=True,
                    published_date_meta=src.published_date,
                )
                if extracted.mode_used == "local_demo":
                    mode_used = "local_demo"
                dropped_total += extracted.dropped_count

                if extracted.published_date:
                    src.published_date = extracted.published_date
                    src.published_date_snippet = extracted.published_date_snippet
                fresh = evaluate_freshness(src.published_date, threshold_days=threshold_days)
                src.freshness_status = fresh.status
                src.freshness_age_days = fresh.age_days
                src.freshness_reason = fresh.reason

                src_model: Optional[str] = None
                for s in extracted.specs:
                    if s.field_key == "model":
                        src_model = normalize_model_number(s.value)
                        src.extracted_model_number = src_model
                        break

                corpus.append(
                    SourceCorpusItem(
                        source_id=src.id,
                        source_title=src.title,
                        reliability_category=src.reliability_category,
                        raw_text=raw_text,
                        pages_json=src.pages_json,
                        url=src.url,
                    )
                )

                for s in extracted.specs:
                    ev = models.Evidence(
                        product_id=product.id,
                        analysis_id=analysis.id,
                        source_id=src.id,
                        page=s.page,
                        url=src.url,
                        snippet=s.snippet,
                        verified_in_source=True,
                    )
                    db.add(ev)
                    db.flush()
                    extraction_ev_ids.append(ev.id)

                    norm = normalize_field_value(s.field_key, s.value)
                    db.add(
                        models.Specification(
                            product_id=product.id,
                            analysis_id=analysis.id,
                            source_id=src.id,
                            evidence_id=ev.id,
                            field_key=s.field_key,
                            raw_value=s.value,
                            normalized_value=norm.normalized,
                            numeric_value=norm.numeric_value,
                            unit=norm.unit,
                            model_variant=src_model,
                        )
                    )
                    db.flush()
                    spec_cnt += 1

                    observations.append(
                        build_spec_observation(
                            source_id=src.id,
                            source_title=src.title,
                            reliability_category=src.reliability_category,
                            field_key=s.field_key,
                            raw_value=s.value,
                            model_variant=src_model,
                            evidence_id=ev.id,
                        )
                    )

                    if s.field_key == "brand" and not product.brand:
                        product.brand = s.value[:120]
                    if s.field_key == "model" and not product.model_number:
                        product.model_number = normalize_model_number(s.value)
                    if s.field_key == "price" and not product.price_display:
                        product.price_display = s.value[:120]

                for c in extracted.claims:
                    ev = models.Evidence(
                        product_id=product.id,
                        analysis_id=analysis.id,
                        source_id=src.id,
                        page=c.page,
                        url=src.url,
                        snippet=c.snippet,
                        verified_in_source=True,
                    )
                    db.add(ev)
                    db.flush()
                    extraction_ev_ids.append(ev.id)

                    claim_row = models.Claim(
                        product_id=product.id,
                        analysis_id=analysis.id,
                        source_id=src.id,
                        evidence_id=ev.id,
                        claim_text=c.claim_text,
                        claim_type=c.claim_type,
                        status="Unverified",
                        reason="Pending verification.",
                        supporting_evidence_ids=[],
                        contradicting_evidence_ids=[],
                    )
                    db.add(claim_row)
                    db.flush()
                    claim_cnt += 1

                    claim_records.append(
                        (
                            claim_row,
                            ClaimInput(
                                claim_id=claim_row.id,
                                source_id=src.id,
                                source_title=src.title,
                                claim_text=c.claim_text,
                                claim_type=c.claim_type,
                                snippet=c.snippet,
                                evidence_id=ev.id,
                            ),
                        )
                    )

            return {
                "specs_extracted": spec_cnt,
                "claims_extracted": claim_cnt,
                "dropped_ungrounded": dropped_total,
                "mode": mode_used,
                "_provenance_evidence_ids": extraction_ev_ids,
            }

        orchestrator.run_step(
            "source_extraction",
            "Evidence Verification",
            True,
            _extract_step,
            {"readable_sources": len(successful_sources)},
        )
        db.commit()

        # --- STAGE 2B (v2 Phase 1): Exact Product Identity Checker ---
        analysis.status = "verifying"
        analysis.progress_message = "Checking product identity, conflicts, claims, conditions, and certifications..."
        db.commit()

        excluded_source_ids: Set[int] = set()
        identity_records: List[Dict[str, Any]] = []

        def _identity_step() -> Dict[str, Any]:
            if injected_step_failure == "product_identity":
                raise RuntimeError("Simulated step failure in product_identity")

            # Choose target reference source: prefer Manufacturer source, else first successful source
            target_src = next(
                (s for s in successful_sources if s.reliability_category == "Manufacturer"),
                successful_sources[0],
            )
            extracted_by_src = {
                s.id: extract_source_identity(s.raw_text or "", s.pages_json, prefer_gemini=(mode_used == "gemini"))
                for s in successful_sources
            }
            target_ext = extracted_by_src[target_src.id]
            if not product.colour and "colour" in target_ext:
                product.colour = target_ext["colour"][0][:120]
            if not product.region_variant and "region_code" in target_ext:
                product.region_variant = target_ext["region_code"][0][:120]
            prov_ids: List[int] = []
            counts: Dict[str, int] = {"EXACT_MATCH": 0, "POSSIBLE_MATCH": 0, "VARIANT_MISMATCH": 0, "INSUFFICIENT_INFO": 0}

            for s in successful_sources:
                ev_res = evaluate_source_identity(
                    target_brand=product.brand,
                    target_model=product.model_number,
                    target_extracted=target_ext,
                    source_extracted=extracted_by_src[s.id],
                    is_target_source=(s.id == target_src.id),
                )
                src_ev_ids: List[int] = []
                for snip, page in ev_res.snippets[:6]:
                    ev = models.Evidence(
                        product_id=product.id,
                        analysis_id=analysis.id,
                        source_id=s.id,
                        page=page,
                        url=s.url,
                        snippet=snip,
                        verified_in_source=True,
                    )
                    db.add(ev)
                    db.flush()
                    src_ev_ids.append(ev.id)
                    prov_ids.append(ev.id)

                # Exclude ONLY VARIANT_MISMATCH sources (and explicit non-matching SKU/model) from conflicts
                # so simple unlabelled manual notes without target model stay backwards-compatible.
                exclude = ev_res.status == "VARIANT_MISMATCH"
                if exclude:
                    excluded_source_ids.add(s.id)

                row = models.ProductIdentityCheck(
                    owner_id=owner_id,
                    product_id=product.id,
                    analysis_id=analysis.id,
                    source_id=s.id,
                    status=ev_res.status,
                    excluded_from_conflicts=exclude,
                    target_fields_json=ev_res.target_fields,
                    source_fields_json=ev_res.source_fields,
                    field_comparisons_json=[
                        {
                            "field_key": fc.field_key,
                            "target_value": fc.target_value,
                            "source_value": fc.source_value,
                            "outcome": fc.outcome,
                            "target_snippet": fc.target_snippet,
                            "source_snippet": fc.source_snippet,
                        }
                        for fc in ev_res.field_comparisons
                    ],
                    reason=ev_res.reason,
                    evidence_ids=src_ev_ids,
                )
                db.add(row)
                db.flush()
                counts[ev_res.status] = counts.get(ev_res.status, 0) + 1
                identity_records.append({
                    "source_id": s.id,
                    "status": ev_res.status,
                    "excluded_from_conflicts": exclude,
                })

            return {
                "counts": counts,
                "excluded_variant_sources": len(excluded_source_ids),
                "_provenance_evidence_ids": prov_ids,
            }

        orchestrator.run_step(
            "product_identity",
            "Product Identity",
            flags.get("FEATURE_IDENTITY", True),
            _identity_step,
            {"sources": len(successful_sources)},
        )
        db.commit()

        # --- STAGE 3: Deterministic verification (conflicts excluding VARIANT_MISMATCH, missing info, claims) ---
        eligible_observations = [o for o in observations if o.source_id not in excluded_source_ids]
        eligible_source_count = max(1, len([s for s in successful_sources if s.id not in excluded_source_ids]))

        conflict_findings = []
        missing_report = evaluate_missing_info(product.category, {o.field_key for o in eligible_observations})
        supported_cnt = contradicted_cnt = unverified_cnt = 0
        claim_summary_list: List[Dict[str, Any]] = []

        def _verify_step() -> Dict[str, Any]:
            nonlocal conflict_findings, missing_report, supported_cnt, contradicted_cnt, unverified_cnt
            if injected_step_failure == "evidence_verification":
                raise RuntimeError("Simulated step failure in evidence_verification")

            conflict_findings = detect_conflicts(
                observations=eligible_observations,
                total_successful_sources=eligible_source_count,
                primary_model=product.model_number,
            )

            present_keys: Set[str] = {o.field_key for o in eligible_observations}
            missing_report = evaluate_missing_info(product.category, present_keys)
            prov_ids: List[int] = []

            for cf in conflict_findings:
                prov_ids.extend(cf.evidence_ids)
                db.add(
                    models.VerificationResult(
                        product_id=product.id,
                        analysis_id=analysis.id,
                        result_type="spec_check",
                        field_key=cf.field_key,
                        label=cf.label,
                        status=cf.status,
                        consensus_value=cf.consensus_value,
                        reason=cf.reason,
                        details_json=cf.details,
                        evidence_ids=cf.evidence_ids,
                    )
                )

            for mf in missing_report.missing_findings:
                db.add(
                    models.VerificationResult(
                        product_id=product.id,
                        analysis_id=analysis.id,
                        result_type="missing_field",
                        field_key=mf.field_key,
                        label=mf.label,
                        status="MISSING",
                        consensus_value=None,
                        reason=mf.reason,
                        details_json={"category": product.category},
                        evidence_ids=[],
                    )
                )

            # Verify claims against non-excluded observations & corpus
            eligible_corpus = [c for c in corpus if c.source_id not in excluded_source_ids]
            corpus_by_id = {c.source_id: c for c in corpus}
            for claim_row, claim_in in claim_records:
                if claim_in.source_id in excluded_source_ids:
                    claim_row.status = "Unverified"
                    claim_row.reason = "Origin source was excluded as a different product variant."
                    unverified_cnt += 1
                    claim_summary_list.append({
                        "claim_text": claim_row.claim_text,
                        "status": claim_row.status,
                        "reason": claim_row.reason,
                    })
                    continue

                outcome = verify_claim(claim_in, eligible_observations, eligible_corpus, prefer_gemini=(mode_used == "gemini"))
                supp_ids = list(outcome.supporting_evidence_ids)
                contra_ids = list(outcome.contradicting_evidence_ids)

                for src_id, snippet, page, role in outcome.semantic_snippets:
                    src_meta = corpus_by_id.get(src_id)
                    ev = models.Evidence(
                        product_id=product.id,
                        analysis_id=analysis.id,
                        source_id=src_id,
                        page=page,
                        url=src_meta.url if src_meta else None,
                        snippet=snippet,
                        verified_in_source=True,
                    )
                    db.add(ev)
                    db.flush()
                    prov_ids.append(ev.id)
                    if role == "supporting":
                        supp_ids.append(ev.id)
                    else:
                        contra_ids.append(ev.id)

                claim_row.status = outcome.status
                claim_row.reason = outcome.reason
                claim_row.supporting_evidence_ids = sorted(set(supp_ids))
                claim_row.contradicting_evidence_ids = sorted(set(contra_ids))
                prov_ids.extend(claim_row.supporting_evidence_ids + claim_row.contradicting_evidence_ids)

                if outcome.status == "Supported":
                    supported_cnt += 1
                elif outcome.status == "Contradicted":
                    contradicted_cnt += 1
                else:
                    unverified_cnt += 1

                claim_summary_list.append({
                    "claim_text": claim_row.claim_text,
                    "status": claim_row.status,
                    "reason": claim_row.reason,
                })

            return {
                "spec_checks": len(conflict_findings),
                "missing_fields": len(missing_report.missing_findings),
                "claims_verified": len(claim_summary_list),
                "excluded_variant_sources": len(excluded_source_ids),
                "_provenance_evidence_ids": prov_ids,
            }

        orchestrator.run_step(
            "evidence_verification",
            "Evidence Verification",
            True,
            _verify_step,
            {"eligible_sources": eligible_source_count},
        )
        db.commit()

        # --- STAGE 4 (v2 Phase 2): Hidden Purchase Conditions ---
        def _conditions_step() -> Dict[str, Any]:
            if injected_step_failure == "purchase_conditions":
                raise RuntimeError("Simulated step failure in purchase_conditions")

            found_total = 0
            dropped_clauses = 0
            prov_ids: List[int] = []
            for src in successful_sources:
                conds, dropped = detect_purchase_conditions(
                    src.raw_text or "",
                    src.pages_json,
                    prefer_gemini=(mode_used == "gemini"),
                )
                dropped_clauses += dropped
                for c in conds:
                    ev = models.Evidence(
                        product_id=product.id,
                        analysis_id=analysis.id,
                        source_id=src.id,
                        page=c.page,
                        url=src.url,
                        snippet=c.clause_text,
                        verified_in_source=True,
                    )
                    db.add(ev)
                    db.flush()
                    prov_ids.append(ev.id)
                    db.add(
                        models.PurchaseCondition(
                            owner_id=owner_id,
                            product_id=product.id,
                            analysis_id=analysis.id,
                            source_id=src.id,
                            evidence_id=ev.id,
                            category=c.category,
                            clause_text=c.clause_text,
                            plain_explanation=c.plain_explanation,
                            location=c.location,
                        )
                    )
                    found_total += 1
            return {
                "conditions_found": found_total,
                "dropped_ungrounded_clauses": dropped_clauses,
                "_provenance_evidence_ids": prov_ids,
            }

        orchestrator.run_step(
            "purchase_conditions",
            "Purchase Risk",
            flags.get("FEATURE_CONDITIONS", True),
            _conditions_step,
            {"sources": len(successful_sources)},
        )
        db.commit()

        # --- STAGE 5 (v2 Phase 3): Certification Extraction & Verification ---
        def _certs_step() -> Dict[str, Any]:
            if injected_step_failure == "certifications":
                raise RuntimeError("Simulated step failure in certifications")

            adapter = BISPublicPortalUnavailableAdapter()
            found = 0
            prov_ids: List[int] = []
            seen_keys: Set[tuple[str, str]] = set()
            for src in successful_sources:
                extracted_certs = extract_certifications_from_text(src.raw_text or "", src.pages_json)
                for ec in extracted_certs:
                    key = (ec.scheme, ec.cert_number)
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    ev = models.Evidence(
                        product_id=product.id,
                        analysis_id=analysis.id,
                        source_id=src.id,
                        page=ec.page,
                        url=src.url,
                        snippet=ec.snippet,
                        verified_in_source=True,
                    )
                    db.add(ev)
                    db.flush()
                    prov_ids.append(ev.id)

                    ver = adapter.verify(ec.scheme, ec.cert_number)
                    db.add(
                        models.CertificationCheck(
                            owner_id=owner_id,
                            product_id=product.id,
                            analysis_id=analysis.id,
                            source_id=src.id,
                            evidence_id=ev.id,
                            scheme=ec.scheme,
                            cert_number=ec.cert_number,
                            format_valid=ec.format_valid,
                            status=ver.status,
                            official_portal_url=ver.official_portal_url,
                            official_source_name=ver.official_source_name,
                            verification_method=ver.verification_method,
                            reason=ver.reason,
                            mismatches_json=ver.mismatches,
                        )
                    )
                    found += 1

            return {
                "certifications_found": found,
                "status_if_zero": "Not stated" if found == 0 else None,
                "_provenance_evidence_ids": prov_ids,
            }

        orchestrator.run_step(
            "certification_check",
            "Consumer Protection",
            flags.get("FEATURE_CERTS", True),
            _certs_step,
            {"sources": len(successful_sources)},
        )
        db.commit()

        # --- STAGE 6: Summary, Explanation, Promise Ledger Snapshot & Vault Auto-Save ---
        conflicts_list = [
            {"field_key": cf.field_key, "label": cf.label, "status": cf.status, "reason": cf.reason}
            for cf in conflict_findings
            if cf.status == "CONFLICTING"
        ]
        consistent_list = [
            {"field_key": cf.field_key, "label": cf.label, "status": cf.status}
            for cf in conflict_findings
            if cf.status == "CONSISTENT"
        ]
        incomplete_list = [
            {"field_key": cf.field_key, "label": cf.label, "status": cf.status}
            for cf in conflict_findings
            if cf.status in ("INCOMPLETE", "SINGLE_SOURCE")
        ]
        missing_list = [
            {"field_key": mf.field_key, "label": mf.label, "reason": mf.reason}
            for mf in missing_report.missing_findings
        ]
        sources_summary = [
            {
                "title": s.title,
                "fetch_status": s.fetch_status,
                "reliability_category": s.reliability_category,
                "freshness_status": s.freshness_status,
                "published_date": s.published_date,
            }
            for s in sources
        ]

        findings_payload: Dict[str, Any] = {
            "product_name": product.name,
            "category": product.category,
            "completeness_pct": missing_report.completeness_pct,
            "conflicts": conflicts_list,
            "consistent": consistent_list,
            "incomplete": incomplete_list,
            "missing_fields": missing_list,
            "claims": claim_summary_list,
            "sources": sources_summary,
        }

        explanation_text, _exp_mode = generate_consumer_explanation(
            findings_payload, prefer_gemini=(mode_used == "gemini")
        )
        recommendations = generate_recommendations(
            conflicts=conflicts_list,
            missing_fields=missing_list,
            claims=claim_summary_list,
            sources=sources_summary,
        )

        # Promise Ledger immutable snapshot (on first run OR re-run if content changed)
        def _ledger_step() -> Dict[str, Any]:
            ev_lookup = {
                e.id: e.snippet
                for e in db.query(models.Evidence).filter(models.Evidence.analysis_id == analysis.id).all()
            }
            specs_snap: Dict[str, Any] = {}
            for cf in conflict_findings:
                first_snip = ev_lookup.get(cf.evidence_ids[0]) if cf.evidence_ids else None
                specs_snap[cf.field_key] = {
                    "label": cf.label,
                    "value": cf.consensus_value,
                    "raw_value": cf.consensus_value,
                    "status": cf.status,
                    "snippet": first_snip,
                }
            claims_snap = [
                {
                    "claim_text": cr.claim_text,
                    "claim_type": cr.claim_type,
                    "status": cr.status,
                    "snippet": ev_lookup.get(cr.evidence_id),
                }
                for cr, _ci in claim_records
                if cr.source_id not in excluded_source_ids
            ]
            text_hash = compute_listing_text_hash([s.raw_text or "" for s in successful_sources if s.id not in excluded_source_ids])
            id_fp = build_identity_fingerprint(product.brand, product.model_number)

            prev_snap = (
                db.query(models.PromiseSnapshot)
                .filter(models.PromiseSnapshot.product_id == product.id)
                .order_by(models.PromiseSnapshot.snapshot_number.desc(), models.PromiseSnapshot.id.desc())
                .first()
            )
            next_num = (prev_snap.snapshot_number + 1) if prev_snap else 1

            snap = models.PromiseSnapshot(
                owner_id=owner_id,
                product_id=product.id,
                analysis_id=analysis.id,
                snapshot_number=next_num,
                listing_text_hash=text_hash,
                identity_fingerprint=id_fp,
                specs_json=specs_snap,
                claims_json=claims_snap,
                sources_json=sources_summary,
                results_summary_json={
                    "completeness_pct": missing_report.completeness_pct,
                    "conflicts_count": len(conflicts_list),
                    "missing_fields_count": len(missing_list),
                    "supported_claims_count": supported_cnt,
                    "contradicted_claims_count": contradicted_cnt,
                    "unverified_claims_count": unverified_cnt,
                },
                is_sample=analysis.is_sample,
            )
            db.add(snap)
            db.flush()

            diff_cnt = 0
            if prev_snap is not None:
                changes = diff_snapshots(
                    {
                        "identity_fingerprint": prev_snap.identity_fingerprint,
                        "specs_json": prev_snap.specs_json,
                        "claims_json": prev_snap.claims_json,
                    },
                    {
                        "identity_fingerprint": snap.identity_fingerprint,
                        "specs_json": snap.specs_json,
                        "claims_json": snap.claims_json,
                    },
                )
                diff_cnt = len(changes)
                db.add(
                    models.SnapshotDiff(
                        owner_id=owner_id,
                        product_id=product.id,
                        from_snapshot_id=prev_snap.id,
                        to_snapshot_id=snap.id,
                        change_count=diff_cnt,
                        changes_json=changes,
                    )
                )

            # Auto-save snapshot entry into owner's Evidence Vault
            if flags.get("FEATURE_VAULT", True) and owner_id:
                db.add(
                    models.VaultItem(
                        owner_id=owner_id,
                        product_id=product.id,
                        analysis_id=analysis.id,
                        item_type="snapshot",
                        title=f"{product.name} — Snapshot #{next_num}",
                        sha256_hash=text_hash,
                        metadata_json={"snapshot_id": snap.id, "changes_from_previous": diff_cnt},
                        is_sample=analysis.is_sample,
                    )
                )

            return {"snapshot_id": snap.id, "snapshot_number": next_num, "diff_changes": diff_cnt}

        orchestrator.run_step(
            "promise_ledger",
            "Consumer Protection",
            flags.get("FEATURE_LEDGER", True),
            _ledger_step,
            {"product_id": product.id},
        )

        # Save final analysis summary
        analysis.mode = mode_used
        analysis.completeness_pct = missing_report.completeness_pct
        analysis.supported_claims_count = supported_cnt
        analysis.contradicted_claims_count = contradicted_cnt
        analysis.unverified_claims_count = unverified_cnt
        analysis.conflicts_count = len(conflicts_list)
        analysis.missing_fields_count = len(missing_list)
        analysis.dropped_ungrounded_count = dropped_total
        analysis.explanation_text = explanation_text
        analysis.recommendations_json = recommendations
        analysis.summary_json = {
            "consistent_count": len(consistent_list),
            "incomplete_count": len(incomplete_list),
            "variant_count": sum(1 for cf in conflict_findings if cf.status == "DIFFERENT_VARIANT"),
            "excluded_variant_sources": len(excluded_source_ids),
            "successful_sources": len(successful_sources),
            "failed_sources": len(sources) - len(successful_sources),
            "total_claims": len(claim_summary_list),
            "failed_steps": orchestrator.failed_steps,
        }
        analysis.status = "complete"
        analysis.progress_message = "Verification complete."
        analysis.completed_at = _utcnow()
        db.commit()

    except Exception as exc:
        logger.exception("Pipeline failed for analysis %s: %s", analysis_id, exc)
        try:
            analysis = db.get(models.AnalysisHistory, analysis_id)
            if analysis is not None:
                analysis.status = "failed"
                analysis.error_message = str(exc)
                analysis.progress_message = "Verification failed."
                analysis.completed_at = _utcnow()
                db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()
