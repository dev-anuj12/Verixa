export type AnalysisStatus =
  | "queued"
  | "collecting"
  | "extracting"
  | "verifying"
  | "complete"
  | "failed";

export interface HealthResponse {
  status: string;
  mode: "gemini" | "local_demo";
  gemini_configured: boolean;
  gemini_model?: string | null;
  database: string;
  version: string;
}

export interface SettingsResponse {
  freshness_threshold_days: number;
  min_review_count?: number;
  feature_flags?: Record<string, boolean>;
  mode: "gemini" | "local_demo";
  gemini_configured: boolean;
  gemini_model: string;
  updated_at?: string | null;
}

export interface UploadedFileInfo {
  file_id: string;
  filename: string;
  source_type: string;
  size_bytes: number;
  stored_path: string;
}

export interface EvidenceItem {
  id: number;
  source_id: number;
  source_title: string;
  source_type: string;
  reliability_category: string;
  page?: number | null;
  url?: string | null;
  snippet: string;
  verified_in_source: boolean;
}

export interface SourceItem {
  id: number;
  source_type: string;
  title: string;
  filename?: string | null;
  url?: string | null;
  is_sample: boolean;
  fetch_status: "pending" | "ok" | "failed";
  fetch_error?: string | null;
  published_date?: string | null;
  published_date_snippet?: string | null;
  reliability_category: string;
  reliability_factors: string[];
  reliability_reason?: string | null;
  freshness_status: "Recent" | "Outdated" | "Unknown date";
  freshness_age_days?: number | null;
  freshness_reason?: string | null;
  extracted_model_number?: string | null;
}

export interface SpecificationItem {
  id: number;
  source_id: number;
  source_title: string;
  field_key: string;
  raw_value: string;
  normalized_value?: string | null;
  numeric_value?: number | null;
  unit?: string | null;
  model_variant?: string | null;
  evidence: EvidenceItem;
}

export interface ClaimItem {
  id: number;
  source_id: number;
  source_title: string;
  claim_text: string;
  claim_type: string;
  status: "Supported" | "Contradicted" | "Unverified";
  reason: string;
  evidence: EvidenceItem;
  supporting_evidence: EvidenceItem[];
  contradicting_evidence: EvidenceItem[];
}

export interface VerificationResultItem {
  id: number;
  result_type: "spec_check" | "missing_field";
  field_key: string;
  label: string;
  status:
    | "CONSISTENT"
    | "CONFLICTING"
    | "SINGLE_SOURCE"
    | "INCOMPLETE"
    | "DIFFERENT_VARIANT"
    | "MISSING";
  consensus_value?: string | null;
  reason: string;
  details_json?: {
    observations?: Array<{
      source_id: number;
      source_title: string;
      reliability_category: string;
      raw_value: string;
      normalized_value: string;
      model_variant?: string | null;
      evidence_id?: number | null;
    }>;
    variants?: string[];
    missing_in_count?: number;
  } | null;
  evidence: EvidenceItem[];
}

export interface ProductImageItem {
  url: string;
  source_url?: string | null;
  source_title?: string | null;
  origin: string;
}

export interface AnalysisListItem {
  id: number;
  product_id: number;
  product_name: string;
  brand?: string | null;
  model_number?: string | null;
  category: string;
  primary_image_url?: string | null;
  price_display?: string | null;
  status: AnalysisStatus;
  mode: "gemini" | "local_demo";
  is_sample: boolean;
  completeness_pct?: number | null;
  supported_claims_count: number;
  contradicted_claims_count: number;
  unverified_claims_count: number;
  conflicts_count: number;
  missing_fields_count: number;
  sources_count: number;
  created_at: string;
  completed_at?: string | null;
}

export interface AnalysisDetail {
  id: number;
  product_id: number;
  product_name: string;
  brand?: string | null;
  model_number?: string | null;
  category: string;
  primary_image_url?: string | null;
  primary_image_attribution?: string | null;
  gallery_images?: ProductImageItem[];
  price_display?: string | null;
  colour?: string | null;
  region_variant?: string | null;
  status: AnalysisStatus;
  mode: "gemini" | "local_demo";
  is_sample: boolean;
  progress_message?: string | null;
  error_message?: string | null;
  freshness_threshold_days: number;
  completeness_pct?: number | null;
  supported_claims_count: number;
  contradicted_claims_count: number;
  unverified_claims_count: number;
  conflicts_count: number;
  missing_fields_count: number;
  dropped_ungrounded_count: number;
  explanation_text?: string | null;
  recommendations: string[];
  summary: Record<string, number>;
  sources: SourceItem[];
  specifications: SpecificationItem[];
  verification_results: VerificationResultItem[];
  claims: ClaimItem[];
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
  provenance_layers?: {
    invoice_extracted?: string[];
    seller_reported?: string[];
    manufacturer_reported?: string[];
    independently_verified?: string[];
    note?: string;
  } | null;
}

export interface DashboardStats {
  products_analyzed: number;
  completed_analyses: number;
  supported_claims: number;
  contradicted_claims: number;
  unverified_claims: number;
  conflicts_found: number;
  missing_fields: number;
  status_breakdown: Array<{ name: string; value: number; color: string }>;
  claim_breakdown: Array<{ name: string; value: number; color: string }>;
  recent_analyses: AnalysisListItem[];
  mode: "gemini" | "local_demo";
}

export interface SampleInfo {
  sample_id: string;
  product_name: string;
  brand: string;
  model_number: string;
  category: string;
  description: string;
  files: string[];
  expected_highlights: string[];
}

export interface CompareResponse {
  id: number;
  mode: "gemini" | "local_demo";
  products: Array<{
    analysis_id: number;
    product_id: number;
    product_name: string;
    brand?: string | null;
    model_number?: string | null;
    category: string;
    is_sample: boolean;
    completeness_pct?: number | null;
    conflicts_count: number;
    supported_claims_count: number;
    contradicted_claims_count: number;
    unverified_claims_count: number;
    missing_fields_count: number;
  }>;
  rows: Array<{
    parameter: string;
    label: string;
    group: "specification" | "verification";
    values: Array<{
      analysis_id: number;
      value: string;
      status: string;
    }>;
  }>;
  explanation_text: string;
  created_at: string;
}
