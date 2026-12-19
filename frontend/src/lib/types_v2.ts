export interface IdentityFieldComparison {
  field_key: string;
  target_value?: string | null;
  source_value?: string | null;
  outcome: string;
  target_snippet?: string | null;
  source_snippet?: string | null;
}

export interface IdentityCheckItem {
  id: number;
  source_id: number;
  source_title: string;
  source_type: string;
  reliability_category: string;
  status: "EXACT_MATCH" | "POSSIBLE_MATCH" | "VARIANT_MISMATCH" | "INSUFFICIENT_INFO";
  excluded_from_conflicts: boolean;
  target_fields: Record<string, string>;
  source_fields: Record<string, string>;
  field_comparisons: IdentityFieldComparison[];
  reason: string;
  evidence: Array<{
    id: number;
    source_id: number;
    source_title: string;
    page?: number | null;
    snippet: string;
  }>;
}

export interface IdentityResponse {
  analysis_id: number;
  product_name: string;
  target_brand?: string | null;
  target_model?: string | null;
  rule_table: Array<{ status: string; rule: string }>;
  checks: IdentityCheckItem[];
}

export interface SnapshotItem {
  id: number;
  analysis_id: number;
  snapshot_number: number;
  listing_text_hash: string;
  identity_fingerprint?: string | null;
  results_summary: Record<string, number>;
  specs_count: number;
  claims_count: number;
  sources_count: number;
  is_sample: boolean;
  created_at: string;
}

export interface SnapshotDiffResponse {
  product_id: number;
  from_snapshot: { id: number; snapshot_number: number; created_at: string; identity_fingerprint?: string | null };
  to_snapshot: { id: number; snapshot_number: number; created_at: string; identity_fingerprint?: string | null };
  change_count: number;
  changes: Array<{
    section: string;
    key: string;
    label: string;
    change_type: "added" | "removed" | "changed" | "VARIANT_DIFFERENCE";
    old_value?: string | null;
    new_value?: string | null;
    old_evidence?: string | null;
    new_evidence?: string | null;
    note?: string | null;
  }>;
}

export interface ConditionsResponse {
  analysis_id: number;
  total: number;
  conditions: Array<{
    id: number;
    category: string;
    category_label: string;
    clause_text: string;
    plain_explanation: string;
    location?: string | null;
    source_id: number;
    source_title: string;
    evidence?: {
      id: number;
      source_title: string;
      reliability_category: string;
      page?: number | null;
      url?: string | null;
      snippet: string;
    } | null;
  }>;
}

export interface NetworkResponse {
  nodes: Array<{
    id: string;
    type: "claim" | "source" | "missing";
    position: { x: number; y: number };
    data: Record<string, unknown>;
  }>;
  edges: Array<{
    id: string;
    source: string;
    target: string;
    label: string;
    relation: string;
    evidence_id?: number | null;
    snippet?: string | null;
    page?: number | null;
  }>;
  counts: {
    claims: number;
    sources: number;
    missing_evidence_nodes: number;
    edges: number;
  };
}

export interface LimitationsResponse {
  counts: {
    sources_submitted: number;
    sources_fetched_ok: number;
    sources_failed_or_blocked: number;
    sources_undated: number;
    sources_outdated: number;
    fields_covered: number;
    fields_applicable: number;
    single_source_fields_count: number;
    missing_fields_count: number;
    excluded_variant_sources_count: number;
  };
  single_source_fields: string[];
  missing_fields: string[];
  limitations: string[];
  separation_note: string;
}

export interface CertificationItem {
  id: number;
  scheme: string;
  cert_number?: string | null;
  format_valid: boolean;
  status: "VERIFIED" | "NOT_FOUND" | "MISMATCH" | "EXPIRED" | "UNABLE_TO_VERIFY" | "NOT_STATED";
  official_portal_url?: string | null;
  official_source_name?: string | null;
  verification_method: string;
  mismatches: string[];
  reason: string;
  verified_at?: string | null;
  source_title: string;
}

export interface CertificationsResponse {
  analysis_id: number;
  listing_cert_status: string;
  note: string;
  official_portals?: Array<{ scheme: string; label: string; url: string }>;
  items: CertificationItem[];
}

export interface ComplaintsResponse {
  insufficient_data: boolean;
  total_reviews: number;
  min_review_count: number;
  label: string;
  message: string;
  batches: Array<{
    id: number;
    source_label: string;
    source_filename?: string | null;
    review_count: number;
    date_min?: string | null;
    date_max?: string | null;
    is_sample: boolean;
  }>;
  date_range?: { min: string; max: string } | null;
  category_counts: Array<{
    category: string;
    count: number;
    label: string;
    excerpts: Array<{
      review_ref: string;
      review_date?: string | null;
      rating?: number | null;
      excerpt: string;
      label: string;
    }>;
  }>;
  claim_comparisons: Array<{
    claim_text: string;
    claim_status: string;
    related_category: string;
    customer_reported_count: number;
    note: string;
  }>;
}

export interface VaultItemOut {
  id: number;
  product_id?: number | null;
  product_name?: string | null;
  analysis_id?: number | null;
  item_type: string;
  title: string;
  original_filename?: string | null;
  mime_type?: string | null;
  size_bytes?: number | null;
  sha256_hash?: string | null;
  metadata: Record<string, unknown>;
  is_sample: boolean;
  has_file: boolean;
  created_at: string;
}

export interface AnalysisStepItem {
  id: number;
  step_name: string;
  service_group: string;
  status: "completed" | "skipped" | "failed" | "degraded";
  duration_ms: number;
  inputs_summary: Record<string, unknown>;
  outputs_summary: Record<string, unknown>;
  provenance_evidence_ids: number[];
  error_message?: string | null;
  created_at: string;
}
