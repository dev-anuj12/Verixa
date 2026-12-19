from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class AppSettings(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    freshness_threshold_days: Mapped[int] = mapped_column(Integer, nullable=False, default=365)
    min_review_count: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    feature_flags_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    brand: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    model_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="laptop")
    primary_image_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    primary_image_attribution: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    gallery_images_json: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    price_display: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    colour: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    region_variant: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    analyses: Mapped[List["AnalysisHistory"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )
    sources: Mapped[List["Source"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )
    specifications: Mapped[List["Specification"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )
    claims: Mapped[List["Claim"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )
    evidence_items: Mapped[List["Evidence"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )
    verification_results: Mapped[List["VerificationResult"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )


class AnalysisHistory(Base):
    __tablename__ = "analysis_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued", index=True)
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="local_demo")
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    progress_message: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    freshness_threshold_days: Mapped[int] = mapped_column(Integer, nullable=False, default=365)

    # Aggregated metrics computed strictly by Python verification engines
    completeness_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    supported_claims_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    contradicted_claims_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unverified_claims_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conflicts_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_fields_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dropped_ungrounded_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    summary_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    explanation_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recommendations_json: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    product: Mapped["Product"] = relationship(back_populates="analyses")
    sources: Mapped[List["Source"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    specifications: Mapped[List["Specification"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    claims: Mapped[List["Claim"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    evidence_items: Mapped[List["Evidence"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    verification_results: Mapped[List["VerificationResult"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)  # pdf, docx, txt, url, manual
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    stored_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    sha256_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    uploaded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fetch_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")  # pending, ok, failed
    fetch_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pages_json: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    published_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # ISO YYYY-MM-DD
    published_date_snippet: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Rule-based reliability classification
    reliability_category: Mapped[str] = mapped_column(String(64), nullable=False, default="Unknown")
    reliability_factors: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    reliability_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Freshness classification
    freshness_status: Mapped[str] = mapped_column(String(32), nullable=False, default="Unknown date")
    freshness_age_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    freshness_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    extracted_model_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    product: Mapped["Product"] = relationship(back_populates="sources")
    analysis: Mapped["AnalysisHistory"] = relationship(back_populates="sources")
    evidence_items: Mapped[List["Evidence"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )
    specifications: Mapped[List["Specification"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )
    claims: Mapped[List["Claim"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )


class Evidence(Base):
    __tablename__ = "evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    page: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    snippet: Mapped[str] = mapped_column(Text, nullable=False)
    verified_in_source: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    product: Mapped["Product"] = relationship(back_populates="evidence_items")
    analysis: Mapped["AnalysisHistory"] = relationship(back_populates="evidence_items")
    source: Mapped["Source"] = relationship(back_populates="evidence_items")


class Specification(Base):
    __tablename__ = "specifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_id: Mapped[int] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    raw_value: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_value: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    numeric_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    model_variant: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    product: Mapped["Product"] = relationship(back_populates="specifications")
    analysis: Mapped["AnalysisHistory"] = relationship(back_populates="specifications")
    source: Mapped["Source"] = relationship(back_populates="specifications")
    evidence: Mapped["Evidence"] = relationship()


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_id: Mapped[int] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False, index=True
    )
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    claim_type: Mapped[str] = mapped_column(String(32), nullable=False, default="marketing")  # safety, marketing, performance, certification
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Unverified")  # Supported, Contradicted, Unverified
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence_ids: Mapped[Optional[list[int]]] = mapped_column(JSON, nullable=True)
    contradicting_evidence_ids: Mapped[Optional[list[int]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    product: Mapped["Product"] = relationship(back_populates="claims")
    analysis: Mapped["AnalysisHistory"] = relationship(back_populates="claims")
    source: Mapped["Source"] = relationship(back_populates="claims")
    evidence: Mapped["Evidence"] = relationship()


class VerificationResult(Base):
    __tablename__ = "verification_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True
    )
    result_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # spec_check, missing_field
    field_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # CONSISTENT, CONFLICTING, SINGLE_SOURCE, INCOMPLETE, DIFFERENT_VARIANT, MISSING
    consensus_value: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    evidence_ids: Mapped[Optional[list[int]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    product: Mapped["Product"] = relationship(back_populates="verification_results")
    analysis: Mapped["AnalysisHistory"] = relationship(back_populates="verification_results")


class Comparison(Base):
    __tablename__ = "comparisons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    analysis_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    explanation_text: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="local_demo")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


# ================== VERIXA v2 Additive Tables ==================

class ProductIdentityCheck(Base):
    __tablename__ = "product_identities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # EXACT_MATCH, POSSIBLE_MATCH, VARIANT_MISMATCH, INSUFFICIENT_INFO
    excluded_from_conflicts: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    target_fields_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    source_fields_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    field_comparisons_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ids: Mapped[Optional[list[int]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class PromiseSnapshot(Base):
    __tablename__ = "promise_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True)
    snapshot_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    listing_text_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    identity_fingerprint: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    specs_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    claims_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    sources_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    results_summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class SnapshotDiff(Base):
    __tablename__ = "snapshot_diffs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    from_snapshot_id: Mapped[int] = mapped_column(ForeignKey("promise_snapshots.id", ondelete="CASCADE"), nullable=False)
    to_snapshot_id: Mapped[int] = mapped_column(ForeignKey("promise_snapshots.id", ondelete="CASCADE"), nullable=False)
    change_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    changes_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class PurchaseCondition(Base):
    __tablename__ = "purchase_conditions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)  # warranty_limit, return_restriction, non_returnable, extra_charge, third_party_terms
    clause_text: Mapped[str] = mapped_column(Text, nullable=False)
    plain_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class CertificationCheck(Base):
    __tablename__ = "certification_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), nullable=True, index=True)
    evidence_id: Mapped[Optional[int]] = mapped_column(ForeignKey("evidence.id", ondelete="CASCADE"), nullable=True, index=True)
    scheme: Mapped[str] = mapped_column(String(32), nullable=False)  # BIS_CRS, BIS_ISI, BIS_IS_STD
    cert_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    format_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="UNABLE_TO_VERIFY")  # VERIFIED, NOT_FOUND, MISMATCH, EXPIRED, UNABLE_TO_VERIFY, NOT_STATED
    official_portal_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    official_source_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verification_method: Mapped[str] = mapped_column(String(64), nullable=False, default="unavailable_external_api")
    manual_record_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    mismatches_json: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ReviewBatch(Base):
    __tablename__ = "review_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True)
    source_label: Mapped[str] = mapped_column(String(255), nullable=False)
    source_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    review_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    date_min: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    date_max: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ReviewItem(Base):
    __tablename__ = "review_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("review_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True)
    review_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    review_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    review_text: Mapped[str] = mapped_column(Text, nullable=False)
    categories_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class VaultItem(Base):
    __tablename__ = "vault_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[Optional[int]] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_id: Mapped[Optional[int]] = mapped_column(ForeignKey("analysis_history.id", ondelete="SET NULL"), nullable=True, index=True)
    item_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # report_pdf, snapshot, source_evidence, invoice, warranty_doc, other
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    stored_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sha256_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class AnalysisStepLog(Base):
    __tablename__ = "analysis_step_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analysis_history.id", ondelete="CASCADE"), nullable=False, index=True)
    step_name: Mapped[str] = mapped_column(String(64), nullable=False)
    service_group: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # completed, skipped, failed, degraded
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    inputs_summary: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    outputs_summary: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    provenance_evidence_ids: Mapped[Optional[list[int]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


# ================== VERIXA v3: Smart Shopping & Invoice Intelligence ==================

class ShoppingSearch(Base):
    __tablename__ = "shopping_searches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    query: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    budget_inr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    requirements_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    source_coverage_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ShoppingListing(Base):
    __tablename__ = "shopping_listings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    search_id: Mapped[int] = mapped_column(ForeignKey("shopping_searches.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(80), nullable=False)
    seller: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    brand: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    model_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    sku: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    ram: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    storage: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    colour: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    region_variant: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    price_inr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="INR")
    image_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    product_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    specs_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    match_group_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    match_status: Mapped[str] = mapped_column(String(32), nullable=False, default="UNMATCHED")
    linked_analysis_id: Mapped[Optional[int]] = mapped_column(ForeignKey("analysis_history.id", ondelete="SET NULL"), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ProductMatch(Base):
    __tablename__ = "product_matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    search_id: Mapped[int] = mapped_column(ForeignKey("shopping_searches.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    canonical_key: Mapped[str] = mapped_column(String(255), nullable=False)
    brand: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    model_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    sku: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    variant_label: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    match_status: Mapped[str] = mapped_column(String(32), nullable=False)  # EXACT_MATCH, POSSIBLE_MATCH, VARIANT_SEPARATED
    listing_ids_json: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ProductRecommendation(Base):
    __tablename__ = "product_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    search_id: Mapped[int] = mapped_column(ForeignKey("shopping_searches.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("shopping_listings.id", ondelete="CASCADE"), nullable=False, index=True)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    score_breakdown_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    why_matches: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    evidence_supported: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    unverified_notes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    compromises: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    buyer_checks: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class InvoiceExtraction(Base):
    __tablename__ = "invoice_extractions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[Optional[int]] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_id: Mapped[Optional[int]] = mapped_column(ForeignKey("analysis_history.id", ondelete="SET NULL"), nullable=True, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    ocr_method: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_ocr_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    invoice_meta_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    extracted_items_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    confirmed_item_index: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_confirmation")  # pending_confirmation, confirmed, ocr_unavailable
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
