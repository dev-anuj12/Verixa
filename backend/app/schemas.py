from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
    code: str = "ERROR"


class HealthResponse(BaseModel):
    status: str
    mode: str
    gemini_configured: bool
    gemini_model: Optional[str] = None
    database: str
    version: str = "1.0.0"


class SettingsResponse(BaseModel):
    freshness_threshold_days: int
    min_review_count: int = 5
    feature_flags: Dict[str, bool] = Field(default_factory=dict)
    mode: str
    gemini_configured: bool
    gemini_model: str
    updated_at: Optional[datetime] = None


class SettingsUpdateRequest(BaseModel):
    freshness_threshold_days: Optional[int] = Field(default=None, ge=1, le=3650)
    min_review_count: Optional[int] = Field(default=None, ge=1, le=500)
    feature_flags: Optional[Dict[str, bool]] = None


# ---- Auth schemas (v2 Platform) ----
class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    is_demo: bool
    created_at: datetime


class AuthRegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)


class AuthLoginRequest(BaseModel):
    email: str
    password: str


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---- Phase 3: Manual Certification Record ----
class ManualCertificationRecordRequest(BaseModel):
    cert_number: Optional[str] = None
    manufacturer: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    expected_manufacturer: Optional[str] = None
    record_status: Optional[str] = None  # operative, expired, not_found
    expiry_date: Optional[str] = None  # YYYY-MM-DD
    official_source_name: Optional[str] = None
    raw_record_text: Optional[str] = None


class UploadedFileInfo(BaseModel):
    file_id: str
    filename: str
    source_type: str
    size_bytes: int
    stored_path: str
    sha256_hash: Optional[str] = None
    mime_type: Optional[str] = None


class UploadResponse(BaseModel):
    files: List[UploadedFileInfo]


class ManualTextInput(BaseModel):
    title: str = Field(default="Manual product text", max_length=255)
    text: str = Field(..., min_length=1, max_length=200_000)
    published_date: Optional[str] = None


class AnalyzeRequest(BaseModel):
    product_name: str = Field(..., min_length=1, max_length=255)
    model_number: Optional[str] = Field(default=None, max_length=120)
    brand: Optional[str] = Field(default=None, max_length=120)
    category: Literal["laptop", "smartphone", "other"] = "laptop"
    urls: List[str] = Field(default_factory=list, max_length=10)
    uploaded_file_ids: List[str] = Field(default_factory=list, max_length=10)
    manual_texts: List[ManualTextInput] = Field(default_factory=list, max_length=10)
    is_sample: bool = False

    @field_validator("product_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("product_name cannot be blank")
        return s


class VerifyRerunRequest(BaseModel):
    analysis_id: int = Field(..., ge=1)


class CompareRequest(BaseModel):
    analysis_ids: List[int] = Field(..., min_length=2, max_length=3)

    @field_validator("analysis_ids")
    @classmethod
    def unique_ids(cls, v: List[int]) -> List[int]:
        if len(set(v)) != len(v):
            raise ValueError("analysis_ids must be distinct")
        return v


class EvidenceOut(BaseModel):
    id: int
    source_id: int
    source_title: str
    source_type: str
    reliability_category: str
    page: Optional[int] = None
    url: Optional[str] = None
    snippet: str
    verified_in_source: bool


class SourceOut(BaseModel):
    id: int
    source_type: str
    title: str
    filename: Optional[str] = None
    url: Optional[str] = None
    is_sample: bool
    fetch_status: str
    fetch_error: Optional[str] = None
    published_date: Optional[str] = None
    published_date_snippet: Optional[str] = None
    reliability_category: str
    reliability_factors: List[str]
    reliability_reason: Optional[str] = None
    freshness_status: str
    freshness_age_days: Optional[int] = None
    freshness_reason: Optional[str] = None
    extracted_model_number: Optional[str] = None


class SpecificationOut(BaseModel):
    id: int
    source_id: int
    source_title: str
    field_key: str
    raw_value: str
    normalized_value: Optional[str] = None
    numeric_value: Optional[float] = None
    unit: Optional[str] = None
    model_variant: Optional[str] = None
    evidence: EvidenceOut


class ClaimOut(BaseModel):
    id: int
    source_id: int
    source_title: str
    claim_text: str
    claim_type: str
    status: str
    reason: str
    evidence: EvidenceOut
    supporting_evidence: List[EvidenceOut] = Field(default_factory=list)
    contradicting_evidence: List[EvidenceOut] = Field(default_factory=list)


class VerificationResultOut(BaseModel):
    id: int
    result_type: str
    field_key: str
    label: str
    status: str
    consensus_value: Optional[str] = None
    reason: str
    details_json: Optional[Dict[str, Any]] = None
    evidence: List[EvidenceOut] = Field(default_factory=list)


class ProductImageOut(BaseModel):
    url: str
    source_url: Optional[str] = None
    source_title: Optional[str] = None
    origin: str = "og:image"


class AnalysisListItemOut(BaseModel):
    id: int
    product_id: int
    product_name: str
    brand: Optional[str] = None
    model_number: Optional[str] = None
    category: str
    primary_image_url: Optional[str] = None
    price_display: Optional[str] = None
    status: str
    mode: str
    is_sample: bool
    completeness_pct: Optional[float] = None
    supported_claims_count: int
    contradicted_claims_count: int
    unverified_claims_count: int
    conflicts_count: int
    missing_fields_count: int
    sources_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None


class AnalysisDetailOut(BaseModel):
    id: int
    product_id: int
    product_name: str
    brand: Optional[str] = None
    model_number: Optional[str] = None
    category: str
    primary_image_url: Optional[str] = None
    primary_image_attribution: Optional[str] = None
    gallery_images: List[ProductImageOut] = Field(default_factory=list)
    price_display: Optional[str] = None
    colour: Optional[str] = None
    region_variant: Optional[str] = None
    status: str
    mode: str
    is_sample: bool
    progress_message: Optional[str] = None
    error_message: Optional[str] = None
    freshness_threshold_days: int
    completeness_pct: Optional[float] = None
    supported_claims_count: int
    contradicted_claims_count: int
    unverified_claims_count: int
    conflicts_count: int
    missing_fields_count: int
    dropped_ungrounded_count: int
    explanation_text: Optional[str] = None
    recommendations: List[str] = Field(default_factory=list)
    summary: Dict[str, Any] = Field(default_factory=dict)
    sources: List[SourceOut] = Field(default_factory=list)
    specifications: List[SpecificationOut] = Field(default_factory=list)
    verification_results: List[VerificationResultOut] = Field(default_factory=list)
    claims: List[ClaimOut] = Field(default_factory=list)
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    provenance_layers: Optional[Dict[str, Any]] = None


class DashboardStatsOut(BaseModel):
    products_analyzed: int
    completed_analyses: int
    supported_claims: int
    contradicted_claims: int
    unverified_claims: int
    conflicts_found: int
    missing_fields: int
    status_breakdown: List[Dict[str, Any]]
    claim_breakdown: List[Dict[str, Any]]
    recent_analyses: List[AnalysisListItemOut]
    mode: str


class SampleInfoOut(BaseModel):
    sample_id: str
    product_name: str
    brand: str
    model_number: str
    category: str
    description: str
    files: List[str]
    expected_highlights: List[str]


class CompareResponse(BaseModel):
    id: int
    mode: str
    products: List[Dict[str, Any]]
    rows: List[Dict[str, Any]]
    explanation_text: str
    created_at: datetime
