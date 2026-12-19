"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  FileText,
  Globe,
  Loader2,
  Plus,
  Trash2,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SampleBadge, StatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { AnalysisDetail, SampleInfo, UploadedFileInfo } from "@/lib/types";

const PIPELINE_STEPS = ["queued", "collecting", "extracting", "verifying", "complete"];

function VerifyContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [productName, setProductName] = useState("");
  const [brand, setBrand] = useState("");
  const [modelNumber, setModelNumber] = useState("");
  const [category, setCategory] = useState<"laptop" | "smartphone" | "other">("laptop");

  const [urls, setUrls] = useState<string[]>([""]);
  const [manualTexts, setManualTexts] = useState<Array<{ title: string; text: string; published_date: string }>>([]);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [uploadedFiles, setUploadedFiles] = useState<UploadedFileInfo[]>([]);
  const [uploadPct, setUploadPct] = useState<number>(0);
  const [uploading, setUploading] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [activeJob, setActiveJob] = useState<AnalysisDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [samples, setSamples] = useState<SampleInfo[]>([]);
  const [loadingSample, setLoadingSample] = useState(false);

  useEffect(() => {
    api.listSamples().then(setSamples).catch(() => {});
  }, []);

  // Poll background job status until complete or failed
  useEffect(() => {
    if (!activeJob) return;
    if (activeJob.status === "complete" || activeJob.status === "failed") return;

    const timer = setInterval(async () => {
      try {
        const updated = await api.getAnalysis(activeJob.id);
        setActiveJob(updated);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed while polling job status.");
        clearInterval(timer);
      }
    }, 900);

    return () => clearInterval(timer);
  }, [activeJob]);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const fileList = Array.from(e.target.files || []);
    if (fileList.length === 0) return;
    setSelectedFiles((prev) => [...prev, ...fileList]);
    setError(null);
    setUploading(true);
    setUploadPct(0);
    try {
      const res = await api.uploadFiles(fileList, (pct) => setUploadPct(pct));
      setUploadedFiles((prev) => [...prev, ...res.files]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "File upload failed.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const removeUploadedFile = (fileId: string) => {
    setUploadedFiles((prev) => prev.filter((f) => f.file_id !== fileId));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!productName.trim()) {
      setError("Please enter a product name.");
      return;
    }
    const cleanUrls = urls.map((u) => u.trim()).filter(Boolean);
    const cleanManual = manualTexts
      .filter((m) => m.text.trim())
      .map((m) => ({
        title: m.title.trim() || "Manual listing text",
        text: m.text.trim(),
        published_date: m.published_date || undefined,
      }));

    if (cleanUrls.length === 0 && uploadedFiles.length === 0 && cleanManual.length === 0) {
      setError("Add at least one source: URL, uploaded file (PDF/DOCX/TXT), or manual text.");
      return;
    }

    setSubmitting(true);
    try {
      const started = await api.analyze({
        product_name: productName.trim(),
        brand: brand.trim() || undefined,
        model_number: modelNumber.trim() || undefined,
        category,
        urls: cleanUrls,
        uploaded_file_ids: uploadedFiles.map((f) => f.file_id),
        manual_texts: cleanManual,
      });
      setActiveJob(started);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start verification.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleLoadSamples = async () => {
    setLoadingSample(true);
    setError(null);
    try {
      const loaded = await api.loadSamples();
      if (loaded.length > 0) {
        const aero = loaded.find((x) => x.product_name.includes("Aero 14")) || loaded[0];
        router.push(`/results/${aero.id}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load sample dataset.");
    } finally {
      setLoadingSample(false);
    }
  };

  const highlightSample = searchParams.get("sample") === "1";

  return (
    <AppShell
      title="Verify Product"
      subtitle="Submit multi-source evidence to detect conflicts, missing fields, and unsupported claims"
    >
      <div className="grid lg:grid-cols-12 gap-6">
        {/* Main Form */}
        <form onSubmit={handleSubmit} className="lg:col-span-8 space-y-6">
          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 flex items-start gap-2.5">
              <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {/* Product Details */}
          <div className="card p-6 space-y-4">
            <h2 className="text-base font-semibold text-navy-900">1. Product Details</h2>
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">
                  Product Name *
                </label>
                <input
                  type="text"
                  required
                  value={productName}
                  onChange={(e) => setProductName(e.target.value)}
                  placeholder="e.g. Aero 14 Ultrabook"
                  className="input-field"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">
                  Category *
                </label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value as "laptop" | "smartphone" | "other")}
                  className="input-field"
                >
                  <option value="laptop">Laptop</option>
                  <option value="smartphone">Smartphone</option>
                  <option value="other">Other</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">
                  Brand (optional)
                </label>
                <input
                  type="text"
                  value={brand}
                  onChange={(e) => setBrand(e.target.value)}
                  placeholder="e.g. AeroTech"
                  className="input-field"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">
                  Model Number (optional)
                </label>
                <input
                  type="text"
                  value={modelNumber}
                  onChange={(e) => setModelNumber(e.target.value)}
                  placeholder="e.g. AX14-2025"
                  className="input-field"
                />
              </div>
            </div>
          </div>

          {/* File Upload */}
          <div className="card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-navy-900">
                2. Upload Documents (PDF, DOCX, TXT)
              </h2>
              <span className="text-xs text-slate-500">Max 10 MB per file</span>
            </div>

            <label className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-6 py-8 text-center cursor-pointer hover:border-accent-500 hover:bg-accent-50/30 transition">
              <Upload className="h-7 w-7 text-accent-600 mb-2" />
              <span className="text-sm font-medium text-navy-900">
                Click to select PDF, DOCX, or TXT files
              </span>
              <span className="text-xs text-slate-500 mt-1">
                Manufacturer datasheets, seller brochures, or exported listings
              </span>
              <input
                type="file"
                multiple
                accept=".pdf,.docx,.txt"
                onChange={handleFileChange}
                className="hidden"
              />
            </label>

            {uploading && (
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs text-slate-600">
                  <span>Uploading files...</span>
                  <span>{uploadPct}%</span>
                </div>
                <div className="h-2 rounded-full bg-slate-200 overflow-hidden">
                  <div
                    className="h-full bg-accent-600 transition-all"
                    style={{ width: `${uploadPct}%` }}
                  />
                </div>
              </div>
            )}

            {uploadedFiles.length > 0 && (
              <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                {uploadedFiles.map((f) => (
                  <li
                    key={f.file_id}
                    className="flex items-center justify-between gap-3 px-3.5 py-2.5 text-sm"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <FileText className="h-4 w-4 text-accent-600 shrink-0" />
                      <span className="truncate font-medium text-navy-900">{f.filename}</span>
                      <span className="text-xs text-slate-500 uppercase">
                        {f.source_type} &middot; {Math.max(1, Math.round(f.size_bytes / 1024))} KB
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => removeUploadedFile(f.file_id)}
                      className="text-slate-400 hover:text-red-600 p-1"
                      aria-label={`Remove ${f.filename}`}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {selectedFiles.length > 0 && uploadedFiles.length === 0 && !uploading && (
              <p className="text-xs text-slate-500">No files successfully uploaded yet.</p>
            )}
          </div>

          {/* URLs */}
          <div className="card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-navy-900">3. Product URLs</h2>
              <button
                type="button"
                onClick={() => setUrls((u) => [...u, ""])}
                className="text-xs font-medium text-accent-600 hover:underline inline-flex items-center gap-1"
              >
                <Plus className="h-3.5 w-3.5" /> Add URL
              </button>
            </div>
            <p className="text-xs text-slate-500">
              Fetched safely (10s timeout, 2 MB cap, private/internal IPs blocked). Failed URLs are reported and excluded.
            </p>
            <div className="space-y-2.5">
              {urls.map((u, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <div className="relative flex-1">
                    <Globe className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
                    <input
                      type="url"
                      value={u}
                      onChange={(e) =>
                        setUrls((prev) => prev.map((v, i) => (i === idx ? e.target.value : v)))
                      }
                      placeholder="https://example.com/product-specs"
                      className="input-field pl-9"
                    />
                  </div>
                  {urls.length > 1 && (
                    <button
                      type="button"
                      onClick={() => setUrls((prev) => prev.filter((_, i) => i !== idx))}
                      className="p-2 text-slate-400 hover:text-red-600"
                      aria-label="Remove URL"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Manual Text */}
          <div className="card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-navy-900">4. Manual Listing Text (optional)</h2>
              <button
                type="button"
                onClick={() =>
                  setManualTexts((m) => [
                    ...m,
                    { title: `Manual source ${m.length + 1}`, text: "", published_date: "" },
                  ])
                }
                className="text-xs font-medium text-accent-600 hover:underline inline-flex items-center gap-1"
              >
                <Plus className="h-3.5 w-3.5" /> Add text snippet
              </button>
            </div>
            {manualTexts.length === 0 ? (
              <p className="text-xs text-slate-500">
                Paste seller listing copy or specifications directly if you don&apos;t have a file or URL.
              </p>
            ) : (
              <div className="space-y-4">
                {manualTexts.map((mt, idx) => (
                  <div key={idx} className="rounded-lg border border-slate-200 p-4 space-y-3 bg-slate-50/60">
                    <div className="flex items-center justify-between gap-2">
                      <input
                        type="text"
                        value={mt.title}
                        onChange={(e) =>
                          setManualTexts((prev) =>
                            prev.map((v, i) => (i === idx ? { ...v, title: e.target.value } : v))
                          )
                        }
                        placeholder="Source title"
                        className="input-field max-w-xs"
                      />
                      <input
                        type="date"
                        value={mt.published_date}
                        onChange={(e) =>
                          setManualTexts((prev) =>
                            prev.map((v, i) =>
                              i === idx ? { ...v, published_date: e.target.value } : v
                            )
                          )
                        }
                        className="input-field max-w-[170px]"
                        title="Optional publication date"
                      />
                      <button
                        type="button"
                        onClick={() => setManualTexts((prev) => prev.filter((_, i) => i !== idx))}
                        className="p-2 text-slate-400 hover:text-red-600"
                        aria-label="Remove manual text"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                    <textarea
                      rows={4}
                      value={mt.text}
                      onChange={(e) =>
                        setManualTexts((prev) =>
                          prev.map((v, i) => (i === idx ? { ...v, text: e.target.value } : v))
                        )
                      }
                      placeholder="Paste product specs or claims here (e.g. RAM: 16 GB, Storage: 512 GB SSD, Battery: 10 hours)..."
                      className="input-field font-mono text-xs"
                    />
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="flex items-center justify-end gap-3">
            <button
              type="submit"
              disabled={submitting || uploading}
              className="btn-primary px-6 py-3"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Starting pipeline...
                </>
              ) : (
                "Run Verification Pipeline"
              )}
            </button>
          </div>
        </form>

        {/* Right Sidebar: Live Status + Sample Demo */}
        <div className="lg:col-span-4 space-y-6">
          {activeJob && (
            <div className="card p-5 space-y-4 border-accent-200">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-navy-900">
                  Live Pipeline Status
                </h3>
                <StatusBadge status={activeJob.status} />
              </div>
              <div className="text-xs text-slate-600">
                {activeJob.progress_message || "Processing..."}
              </div>
              <div className="space-y-1.5">
                {PIPELINE_STEPS.map((step, i) => {
                  const curIdx = PIPELINE_STEPS.indexOf(activeJob.status);
                  const done = curIdx > i || activeJob.status === "complete";
                  const active = activeJob.status === step && activeJob.status !== "complete";
                  return (
                    <div key={step} className="flex items-center gap-2 text-xs">
                      {done ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                      ) : active ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-accent-600" />
                      ) : (
                        <span className="h-3.5 w-3.5 rounded-full border border-slate-300 inline-block" />
                      )}
                      <span className={`capitalize ${done || active ? "text-navy-900 font-medium" : "text-slate-400"}`}>
                        {step}
                      </span>
                    </div>
                  );
                })}
              </div>

              {/* Per-source status / fetch errors */}
              {activeJob.sources.length > 0 && (
                <div className="border-t border-slate-100 pt-3 space-y-2">
                  <div className="text-xs font-medium text-slate-700">Sources</div>
                  {activeJob.sources.map((s) => (
                    <div key={s.id} className="rounded-lg bg-slate-50 border border-slate-200 p-2 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate font-medium text-navy-900">{s.title}</span>
                        <span
                          className={`uppercase font-semibold text-[10px] ${
                            s.fetch_status === "ok"
                              ? "text-emerald-700"
                              : s.fetch_status === "failed"
                              ? "text-red-700"
                              : "text-slate-500"
                          }`}
                        >
                          {s.fetch_status}
                        </span>
                      </div>
                      {s.fetch_error && (
                        <div className="text-red-700 mt-1 break-words">{s.fetch_error}</div>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {activeJob.error_message && (
                <div className="rounded-lg bg-red-50 border border-red-200 p-2.5 text-xs text-red-700">
                  {activeJob.error_message}
                </div>
              )}

              {activeJob.status === "complete" && (
                <button
                  type="button"
                  onClick={() => router.push(`/results/${activeJob.id}`)}
                  className="btn-primary w-full"
                >
                  Open Verification Results →
                </button>
              )}
            </div>
          )}

          {/* Optional Judge Demo Loader (collapsed by default in normal user workflows) */}
          <details
            open={highlightSample}
            className={`card p-5 ${highlightSample ? "ring-2 ring-accent-500" : ""}`}
          >
            <summary className="flex items-center justify-between cursor-pointer list-none">
              <span className="text-sm font-semibold text-navy-900">Optional Judge Demo Dataset</span>
              <SampleBadge />
            </summary>
            <div className="mt-3 space-y-3 pt-3 border-t border-slate-100">
              <p className="text-xs text-slate-600 leading-relaxed">
                Separate from real user verifications. Runs the live pipeline on bundled fictional
                files (Aero 14 &amp; Zenith Pro 15) labelled <strong>Sample data</strong>.
              </p>
              {samples.length > 0 && (
                <div className="space-y-2">
                  {samples.map((s) => (
                    <div key={s.sample_id} className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-xs">
                      <div className="font-semibold text-navy-900">{s.product_name}</div>
                      <div className="text-slate-500">
                        {s.brand} &middot; {s.model_number} &middot; {s.files.length} files
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <button
                type="button"
                onClick={handleLoadSamples}
                disabled={loadingSample}
                className="btn-secondary w-full"
              >
                {loadingSample ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" /> Running demo pipeline...
                  </>
                ) : (
                  <>
                    <Database className="h-4 w-4" /> Load Judge Demo Dataset
                  </>
                )}
              </button>
            </div>
          </details>
        </div>
      </div>
    </AppShell>
  );
}

export default function VerifyPage() {
  return (
    <Suspense
      fallback={
        <AppShell title="Verify Product">
          <div className="card p-12 text-center text-sm text-slate-500">Loading form...</div>
        </AppShell>
      }
    >
      <VerifyContent />
    </Suspense>
  );
}
