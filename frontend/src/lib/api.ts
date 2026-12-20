import { clearAuthSession, getToken, saveAuthSession, type AuthUser } from "./auth";
import type {
  AnalysisDetail,
  AnalysisListItem,
  CompareResponse,
  DashboardStats,
  HealthResponse,
  SampleInfo,
  SettingsResponse,
  UploadedFileInfo,
} from "./types";
import type {
  AnalysisStepItem,
  CertificationsResponse,
  ComplaintsResponse,
  ConditionsResponse,
  IdentityResponse,
  LimitationsResponse,
  NetworkResponse,
  SnapshotDiffResponse,
  SnapshotItem,
  VaultItemOut,
} from "./types_v2";
import type {
  ExploreCompareResponse,
  ExploreProductDetail,
  ExploreSearchResponse,
  IntegrationProviderStatus,
  IntegrationTestResult,
  InvoiceExtractionRecord,
  ShoppingSearchResponse,
  ShoppingSourceCoverage,
} from "./types_v3";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

async function parseError(res: Response): Promise<string> {
  try {
    const data = await res.json();
    return data.detail || data.error || `Request failed (${res.status})`;
  } catch {
    return `Request failed (${res.status})`;
  }
}

function authHeaders(extra?: HeadersInit): HeadersInit {
  const token = getToken();
  const base: Record<string, string> = {};
  if (token) base["Authorization"] = `Bearer ${token}`;
  if (extra) {
    Object.entries(extra as Record<string, string>).forEach(([k, v]) => {
      base[k] = v;
    });
  }
  return base;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: authHeaders(init?.headers),
    cache: "no-store",
  });
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/api/auth/")) {
      clearAuthSession();
    }
    const err = new Error(await parseError(res)) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  return (await res.json()) as T;
}

export async function downloadAuthenticatedFile(url: string, fallbackFilename: string): Promise<void> {
  const res = await fetch(url, {
    headers: authHeaders(),
    cache: "no-store",
  });
  if (!res.ok) {
    if (res.status === 401) clearAuthSession();
    throw new Error(await parseError(res));
  }
  const cd = res.headers.get("content-disposition") || "";
  const m = cd.match(/filename="([^"]+)"/i);
  const filename = m ? m[1] : fallbackFilename;
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(objUrl), 2000);
}

export async function ensureDemoSession(): Promise<AuthUser | null> {
  if (getToken()) return null;
  try {
    const data = await api.loginDemo();
    saveAuthSession(data.access_token, data.user);
    return data.user;
  } catch {
    return null;
  }
}

export const api = {
  // Auth
  register: (payload: { email: string; full_name: string; password: string }) =>
    apiFetch<{ access_token: string; user: AuthUser }>("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  login: (payload: { email: string; password: string }) =>
    apiFetch<{ access_token: string; user: AuthUser }>("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  loginDemo: () =>
    apiFetch<{ access_token: string; user: AuthUser }>("/api/auth/demo", {
      method: "POST",
    }),
  me: () => apiFetch<AuthUser>("/api/auth/me"),

  // Core v1
  health: () => apiFetch<HealthResponse>("/api/health"),
  dashboardStats: () => apiFetch<DashboardStats>("/api/dashboard/stats"),
  listHistory: (limit = 50, offset = 0) =>
    apiFetch<AnalysisListItem[]>(`/api/history?limit=${limit}&offset=${offset}`),
  getAnalysis: (id: number) => apiFetch<AnalysisDetail>(`/api/history/${id}`),
  deleteAnalysis: (id: number) =>
    apiFetch<{ deleted: boolean; id: number }>(`/api/history/${id}`, {
      method: "DELETE",
    }),
  rerunVerification: (analysisId: number) =>
    apiFetch<AnalysisDetail>("/api/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ analysis_id: analysisId }),
    }),
  analyze: (payload: {
    product_name: string;
    brand?: string;
    model_number?: string;
    category: "laptop" | "smartphone" | "other";
    urls: string[];
    uploaded_file_ids: string[];
    manual_texts: Array<{ title: string; text: string; published_date?: string }>;
  }) =>
    apiFetch<AnalysisDetail>("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadFiles: (
    files: File[],
    onProgress?: (pct: number) => void
  ): Promise<{ files: UploadedFileInfo[] }> =>
    new Promise((resolve, reject) => {
      const formData = new FormData();
      files.forEach((f) => formData.append("files", f));
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE}/api/upload`);
      const token = getToken();
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable && onProgress) {
          onProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText));
          } catch {
            reject(new Error("Invalid upload response from server."));
          }
        } else {
          try {
            const err = JSON.parse(xhr.responseText);
            reject(new Error(err.detail || err.error || `Upload failed (${xhr.status})`));
          } catch {
            reject(new Error(`Upload failed (${xhr.status})`));
          }
        }
      };
      xhr.onerror = () => reject(new Error("Network error during file upload."));
      xhr.send(formData);
    }),
  compare: (analysisIds: number[]) =>
    apiFetch<CompareResponse>("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ analysis_ids: analysisIds }),
    }),
  listSamples: () => apiFetch<SampleInfo[]>("/api/samples"),
  loadSamples: () =>
    apiFetch<AnalysisDetail[]>("/api/samples/load", {
      method: "POST",
    }),
  getSettings: () => apiFetch<SettingsResponse>("/api/settings"),
  updateSettings: (payload: {
    freshness_threshold_days?: number;
    min_review_count?: number;
    feature_flags?: Record<string, boolean>;
  }) =>
    apiFetch<SettingsResponse>("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  reportUrl: (analysisId: number) => `${API_BASE}/api/report/${analysisId}`,
  downloadReport: (analysisId: number) =>
    downloadAuthenticatedFile(`${API_BASE}/api/report/${analysisId}`, `verixa_report_${analysisId}.pdf`),

  // v2 Endpoints
  getIdentity: (analysisId: number) =>
    apiFetch<IdentityResponse>(`/api/analyses/${analysisId}/identity`),
  getSnapshots: (productId: number) =>
    apiFetch<{ product_id: number; product_name: string; total: number; items: SnapshotItem[] }>(
      `/api/products/${productId}/snapshots`
    ),
  getSnapshotDiff: (productId: number, fromId: number, toId: number) =>
    apiFetch<SnapshotDiffResponse>(
      `/api/products/${productId}/snapshots/diff?from=${fromId}&to=${toId}`
    ),
  getConditions: (analysisId: number) =>
    apiFetch<ConditionsResponse>(`/api/analyses/${analysisId}/conditions`),
  getNetwork: (analysisId: number) =>
    apiFetch<NetworkResponse>(`/api/analyses/${analysisId}/network`),
  getLimitations: (analysisId: number) =>
    apiFetch<LimitationsResponse>(`/api/analyses/${analysisId}/limitations`),
  getCertifications: (analysisId: number) =>
    apiFetch<CertificationsResponse>(`/api/analyses/${analysisId}/certifications`),
  submitManualCert: (
    certId: number,
    payload: {
      cert_number?: string;
      manufacturer?: string;
      brand?: string;
      model?: string;
      record_status?: string;
      expiry_date?: string;
      raw_record_text?: string;
    }
  ) =>
    apiFetch(`/api/certifications/${certId}/manual-record`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadReviews: (analysisId: number, file: File, sourceLabel: string) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("source_label", sourceLabel);
    return apiFetch<ComplaintsResponse>(`/api/analyses/${analysisId}/reviews`, {
      method: "POST",
      body: fd,
    });
  },
  getComplaints: (analysisId: number) =>
    apiFetch<ComplaintsResponse>(`/api/analyses/${analysisId}/complaints`),
  listVault: (itemType?: string) => {
    const qs = itemType ? `?item_type=${encodeURIComponent(itemType)}` : "";
    return apiFetch<{ total: number; items: VaultItemOut[] }>(`/api/vault${qs}`);
  },
  uploadVault: (payload: {
    title: string;
    item_type: string;
    file: File;
    product_id?: number;
    analysis_id?: number;
  }) => {
    const fd = new FormData();
    fd.append("title", payload.title);
    fd.append("item_type", payload.item_type);
    if (payload.product_id) fd.append("product_id", String(payload.product_id));
    if (payload.analysis_id) fd.append("analysis_id", String(payload.analysis_id));
    fd.append("file", payload.file);
    return apiFetch<VaultItemOut>("/api/vault", {
      method: "POST",
      body: fd,
    });
  },
  deleteVault: (id: number) =>
    apiFetch<{ deleted: boolean; id: number }>(`/api/vault/${id}`, {
      method: "DELETE",
    }),
  vaultDownloadUrl: (id: number) => `${API_BASE}/api/vault/${id}/download`,
  downloadVaultItem: (id: number, fallbackFilename: string) =>
    downloadAuthenticatedFile(`${API_BASE}/api/vault/${id}/download`, fallbackFilename),
  getSteps: (analysisId: number) =>
    apiFetch<{ analysis_id: number; steps: AnalysisStepItem[] }>(
      `/api/analyses/${analysisId}/steps`
    ),
  uploadProductImage: (productId: number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiFetch<{
      primary_image_url: string;
      gallery_images: Array<{
        url: string;
        source_url?: string | null;
        source_title?: string | null;
        origin: string;
      }>;
    }>(`/api/products/${productId}/image`, {
      method: "POST",
      body: fd,
    });
  },
  fetchAuthorizedImageObjectUrl: async (relativePath: string): Promise<string> => {
    const res = await fetch(`${API_BASE}${relativePath}`, {
      headers: authHeaders(),
      cache: "no-store",
    });
    if (!res.ok) throw new Error("Image unavailable");
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },

  // v3: Smart Shopping & AI Invoice Upload
  getShoppingSources: () =>
    apiFetch<{ sources: ShoppingSourceCoverage[] }>("/api/shopping/sources"),
  searchShopping: (payload: {
    query: string;
    category?: string;
    budget_inr?: number;
    brand?: string;
    min_ram_gb?: number;
    min_storage_gb?: number;
    intended_usage?: string;
    direct_urls?: string[];
    include_demo?: boolean;
  }) =>
    apiFetch<ShoppingSearchResponse>("/api/shopping/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  verifyShoppingListing: (payload: {
    listing_ids: number[];
    category: string;
    manufacturer_url?: string;
  }) =>
    apiFetch<AnalysisDetail>("/api/shopping/verify-listing", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadInvoice: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiFetch<InvoiceExtractionRecord>("/api/invoices/upload", {
      method: "POST",
      body: fd,
    });
  },
  listInvoices: () =>
    apiFetch<{ total: number; items: InvoiceExtractionRecord[] }>("/api/invoices"),
  deleteInvoice: (id: number) =>
    apiFetch<{ deleted: boolean; id: number }>(`/api/invoices/${id}`, {
      method: "DELETE",
    }),
  downloadInvoice: (id: number, fallbackFilename: string) =>
    downloadAuthenticatedFile(`${API_BASE}/api/invoices/${id}/download`, fallbackFilename),
  confirmInvoice: (
    invoiceId: number,
    payload: {
      item_index: number;
      product_name: string;
      brand?: string;
      model_number?: string;
      serial_number?: string;
      category: string;
      purchase_price?: number;
      currency?: string;
      warranty?: string;
      seller_name?: string;
      gstin?: string;
      invoice_number?: string;
      invoice_date?: string;
      manufacturer_url?: string;
      confirm_ambiguous_identity?: boolean;
    }
  ) =>
    apiFetch<AnalysisDetail & { manufacturer_note?: string }>(`/api/invoices/${invoiceId}/confirm`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getIntegrationsStatus: () =>
    apiFetch<{ providers: IntegrationProviderStatus[] }>("/api/integrations/status"),
  testIntegration: (providerId: string) =>
    apiFetch<{ result: IntegrationTestResult; providers: IntegrationProviderStatus[] }>(
      "/api/integrations/test",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider_id: providerId }),
      }
    ),
  exploreSources: () => apiFetch<{ sources: ShoppingSourceCoverage[] }>("/api/explore/sources"),
  exploreSearch: (params: {
    q: string;
    category?: string;
    brand?: string;
    min_price?: number;
    max_price?: number;
    retailer?: string;
    availability?: string;
    sort?: string;
    direct_urls?: string[];
    include_demo?: boolean;
  }) => {
    const qs = new URLSearchParams();
    qs.set("q", params.q);
    if (params.category) qs.set("category", params.category);
    if (params.brand) qs.set("brand", params.brand);
    if (params.min_price != null) qs.set("min_price", String(params.min_price));
    if (params.max_price != null) qs.set("max_price", String(params.max_price));
    if (params.retailer) qs.set("retailer", params.retailer);
    if (params.availability) qs.set("availability", params.availability);
    if (params.sort) qs.set("sort", params.sort);
    if (params.direct_urls && params.direct_urls.length > 0) {
      qs.set("direct_urls", params.direct_urls.join(","));
    }
    if (params.include_demo) qs.set("include_demo", "true");
    return apiFetch<ExploreSearchResponse>(`/api/explore/search?${qs.toString()}`);
  },
  exploreProduct: (listingId: number) =>
    apiFetch<ExploreProductDetail>(`/api/explore/product/${listingId}`),
  exploreCompare: (listingIds: number[]) =>
    apiFetch<ExploreCompareResponse>("/api/explore/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ listing_ids: listingIds }),
    }),
  exploreVerify: (payload: {
    listing_ids: number[];
    category?: string;
    manufacturer_url?: string;
  }) =>
    apiFetch<AnalysisDetail>("/api/explore/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
};

export function formatDate(iso?: string | null): string {
  if (!iso) return "Not available";
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    const dd = String(d.getDate()).padStart(2, "0");
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const yyyy = d.getFullYear();
    return `${dd}-${mm}-${yyyy}`;
  } catch {
    return iso;
  }
}
