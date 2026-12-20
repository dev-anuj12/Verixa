export interface ShoppingSourceCoverage {
  platform: string;
  display_name: string;
  available: boolean;
  status: string;
  message: string;
  required_env_vars: string[];
  results_count?: number;
}

export interface ShoppingListingItem {
  id: number;
  platform: string;
  seller?: string | null;
  title: string;
  brand?: string | null;
  model_number?: string | null;
  sku?: string | null;
  ram?: string | null;
  storage?: string | null;
  colour?: string | null;
  region_variant?: string | null;
  price_inr?: number | null;
  currency: string;
  image_url?: string | null;
  product_url?: string | null;
  specs: Record<string, string>;
  match_group_id?: number | null;
  match_status: string;
  linked_analysis_id?: number | null;
  is_demo: boolean;
  fetched_at: string;
}

export interface ProductMatchGroup {
  id: number;
  canonical_key: string;
  brand?: string | null;
  model_number?: string | null;
  sku?: string | null;
  variant_label?: string | null;
  match_status: "EXACT_MATCH" | "POSSIBLE_MATCH" | "VARIANT_SEPARATED";
  listing_ids: number[];
  reason: string;
}

export interface ProductRecommendationItem {
  listing_id: number;
  rank: number;
  score_breakdown: {
    requirement_points: number;
    core_specs_present: number;
    core_specs_total: number;
    method: string;
  };
  why_matches: string[];
  evidence_supported: string[];
  unverified_notes: string[];
  compromises: string[];
  buyer_checks: string[];
}

export interface ShoppingSearchResponse {
  search_id: number;
  query: string;
  parsed_requirements: {
    category?: string | null;
    budget_inr?: number | null;
    min_ram_gb?: number | null;
    min_storage_gb?: number | null;
    intended_usage?: string | null;
    brand?: string | null;
  };
  source_coverage: ShoppingSourceCoverage[];
  listings: ShoppingListingItem[];
  matches: ProductMatchGroup[];
  recommendations: ProductRecommendationItem[];
  is_demo: boolean;
  created_at: string;
}

export interface InvoiceProductItem {
  index: number;
  product_name: string;
  brand?: string | null;
  model_number?: string | null;
  serial_number?: string | null;
  purchase_price?: number | null;
  currency: string;
  quantity: number;
  warranty?: string | null;
  snippet: string;
  page: number;
  missing_fields: string[];
  ambiguous_identity: boolean;
  fields_present_ratio: string;
}

export interface InvoiceExtractionRecord {
  id: number;
  product_id?: number | null;
  analysis_id?: number | null;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  sha256_hash: string;
  ocr_method: string;
  ocr_message?: string | null;
  mode_used?: string;
  invoice_meta: {
    seller_name?: string | null;
    gstin?: string | null;
    invoice_number?: string | null;
    invoice_date?: string | null;
    missing_meta_fields?: string[];
  };
  items: InvoiceProductItem[];
  confirmed_item_index?: number | null;
  status: "pending_confirmation" | "confirmed" | "ocr_unavailable";
  created_at: string;
}

export interface IntegrationProviderStatus {
  provider_id: string;
  provider_name: string;
  category: string;
  configured: boolean;
  connection_status: string;
  last_successful_connection?: string | null;
  last_checked_at?: string | null;
  missing_credentials: string[];
  required_env_vars: string[];
  docs_url?: string | null;
  notes: string;
}

export interface IntegrationTestResult {
  provider_id: string;
  ok: boolean;
  status: string;
  message: string;
}

export interface ExploreListing extends ShoppingListingItem {
  variant_key: string;
  availability: string;
  raw_text?: string | null;
  original_price_inr?: number | null;
  discount_pct?: number | null;
  rating?: number | null;
  review_count?: number | null;
}

export interface ExploreSearchResponse {
  search_id?: number | null;
  query: string;
  category: string;
  is_demo: boolean;
  cache_hit: boolean;
  total_results: number;
  listings: ExploreListing[];
  matches: ProductMatchGroup[];
  coverage: ShoppingSourceCoverage[];
  available_brands: string[];
  available_retailers: string[];
}

export interface ExploreProductDetail {
  listing: ExploreListing;
  exact_retailer_matches: ExploreListing[];
  variant_warnings: string[];
}

export interface ExploreCompareResponse {
  items: ExploreListing[];
  variant_mismatch: boolean;
  variant_warning?: string | null;
  pricing: {
    lowest_price_inr?: number | null;
    highest_price_inr?: number | null;
    price_spread_inr?: number | null;
  };
  spec_rows: Array<{
    field_key: string;
    label: string;
    values: Record<string, string>;
    status: "CONSISTENT" | "CONFLICTING" | "DIFFERENT_VARIANT" | "MISSING";
  }>;
  conflicting_fields: string[];
  missing_fields_by_listing: Record<string, string[]>;
  evidence_note: string;
}
