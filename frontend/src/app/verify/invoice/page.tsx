"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileText,
  Loader2,
  Lock,
  ReceiptText,
  ShieldCheck,
  Trash2,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, formatDate } from "@/lib/api";
import type { InvoiceExtractionRecord } from "@/lib/types_v3";

export default function InvoiceUploadPage() {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [current, setCurrent] = useState<InvoiceExtractionRecord | null>(null);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [pastInvoices, setPastInvoices] = useState<InvoiceExtractionRecord[]>([]);

  // Editable confirmation fields
  const [form, setForm] = useState({
    product_name: "",
    brand: "",
    model_number: "",
    serial_number: "",
    category: "laptop",
    purchase_price: "",
    warranty: "",
    seller_name: "",
    gstin: "",
    invoice_number: "",
    invoice_date: "",
    manufacturer_url: "",
    confirm_ambiguous_identity: false,
  });

  const loadList = () => {
    api
      .listInvoices()
      .then((res) => setPastInvoices(res.items))
      .catch(() => {});
  };

  useEffect(() => {
    loadList();
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const populateFormFromRecord = (rec: InvoiceExtractionRecord, idx: number) => {
    const item = rec.items[idx];
    setForm({
      product_name: item?.product_name || "",
      brand: item?.brand || "",
      model_number: item?.model_number || "",
      serial_number: item?.serial_number || "",
      category: "laptop",
      purchase_price: item?.purchase_price != null ? String(item.purchase_price) : "",
      warranty: item?.warranty || "",
      seller_name: rec.invoice_meta.seller_name || "",
      gstin: rec.invoice_meta.gstin || "",
      invoice_number: rec.invoice_meta.invoice_number || "",
      invoice_date: rec.invoice_meta.invoice_date || "",
      manufacturer_url: "",
      confirm_ambiguous_identity: false,
    });
  };

  const handleFileSelect = (selected: File | null) => {
    if (!selected) return;
    setFile(selected);
    setError(null);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    if (selected.type.startsWith("image/")) {
      setPreviewUrl(URL.createObjectURL(selected));
    } else {
      setPreviewUrl(null);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const rec = await api.uploadInvoice(file);
      setCurrent(rec);
      setSelectedIdx(0);
      populateFormFromRecord(rec, 0);
      loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invoice upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!current) return;
    setConfirming(true);
    setError(null);
    try {
      const res = await api.confirmInvoice(current.id, {
        item_index: selectedIdx,
        product_name: form.product_name.trim(),
        brand: form.brand.trim() || undefined,
        model_number: form.model_number.trim() || undefined,
        serial_number: form.serial_number.trim() || undefined,
        category: form.category,
        purchase_price: form.purchase_price ? Number(form.purchase_price) : undefined,
        currency: "INR",
        warranty: form.warranty.trim() || undefined,
        seller_name: form.seller_name.trim() || undefined,
        gstin: form.gstin.trim() || undefined,
        invoice_number: form.invoice_number.trim() || undefined,
        invoice_date: form.invoice_date.trim() || undefined,
        manufacturer_url: form.manufacturer_url.trim() || undefined,
        confirm_ambiguous_identity: form.confirm_ambiguous_identity,
      });
      router.push(`/results/${res.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to confirm invoice.");
    } finally {
      setConfirming(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm("Delete this private invoice file and its extraction record?")) return;
    try {
      await api.deleteInvoice(id);
      if (current?.id === id) setCurrent(null);
      loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  };

  const activeExtractedItem = current?.items[selectedIdx];

  return (
    <AppShell
      title="Upload Bill (AI Invoice Intelligence)"
      subtitle="Upload Indian retail or GST invoices (PDF, JPG, PNG) to extract products, confirm details, and run verification"
    >
      <div className="space-y-6">
        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600 flex items-start gap-2.5 shadow-sm">
          <Lock className="h-4 w-4 text-accent-600 mt-0.5 shrink-0" />
          <span>
            <strong>Privacy &amp; Proof Boundary:</strong> Invoices are stored privately scoped to
            your account and customer PII is redacted before AI prompts. An invoice is proof of
            purchase — not verification that every technical marketing claim is true.
          </span>
        </div>

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 flex items-start gap-2">
            <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="grid lg:grid-cols-12 gap-6">
          {/* Upload Panel */}
          <form onSubmit={handleUpload} className="lg:col-span-5 card p-5 space-y-4 h-fit">
            <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
              <ReceiptText className="h-4 w-4 text-accent-600" />
              1. Upload Invoice (PDF / JPG / PNG)
            </h2>

            <label
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                handleFileSelect(e.dataTransfer.files?.[0] || null);
              }}
              className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-5 py-8 text-center cursor-pointer hover:border-accent-500 hover:bg-accent-50/30 transition"
            >
              <Upload className="h-7 w-7 text-accent-600 mb-2" />
              <span className="text-sm font-medium text-navy-900">
                Drop invoice here or click to browse
              </span>
              <span className="text-xs text-slate-500 mt-1">
                PDF, JPG, JPEG, or PNG (max 10 MB)
              </span>
              <input
                type="file"
                accept=".pdf,.png,.jpg,.jpeg"
                onChange={(e) => handleFileSelect(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>

            {file && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-2 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-navy-900 truncate flex items-center gap-1.5">
                    <FileText className="h-3.5 w-3.5 text-accent-600" />
                    {file.name}
                  </span>
                  <span className="text-slate-500">{Math.max(1, Math.round(file.size / 1024))} KB</span>
                </div>
                {previewUrl && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={previewUrl}
                    alt="Selected invoice preview"
                    className="max-h-44 w-full object-contain rounded border border-slate-200 bg-white"
                  />
                )}
              </div>
            )}

            <button type="submit" disabled={!file || uploading} className="btn-primary w-full">
              {uploading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Running OCR &amp; Extraction...
                </>
              ) : (
                "Extract Invoice Details"
              )}
            </button>
          </form>

          {/* Confirmation Form */}
          <div className="lg:col-span-7 space-y-5">
            {!current ? (
              <div className="card p-10 text-center space-y-2 text-slate-500">
                <ReceiptText className="h-8 w-8 mx-auto text-slate-300" />
                <div className="text-sm font-medium text-navy-900">
                  Upload an invoice to review &amp; confirm extracted product fields
                </div>
                <p className="text-xs">
                  VERIXA never creates product records silently without your confirmation.
                </p>
              </div>
            ) : (
              <form onSubmit={handleConfirm} className="card p-5 sm:p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-base font-semibold text-navy-900">
                    2. Confirm Extracted Product Information
                  </h2>
                  <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
                    OCR: {current.ocr_method}
                  </span>
                </div>

                {current.ocr_message && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                    {current.ocr_message}
                  </div>
                )}

                {/* Multi-product selector */}
                {current.items.length > 1 && (
                  <div className="space-y-1.5">
                    <div className="text-xs font-medium text-slate-700">
                      Multiple products detected ({current.items.length}). Select one to verify:
                    </div>
                    <div className="grid sm:grid-cols-2 gap-2">
                      {current.items.map((it, idx) => (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => {
                            setSelectedIdx(idx);
                            populateFormFromRecord(current, idx);
                          }}
                          className={`text-left rounded-lg border p-2.5 text-xs transition ${
                            selectedIdx === idx
                              ? "border-accent-600 bg-accent-50/50 ring-1 ring-accent-600"
                              : "border-slate-200 bg-white"
                          }`}
                        >
                          <div className="font-semibold text-navy-900 truncate">{it.product_name}</div>
                          <div className="text-slate-500 mt-0.5">
                            Fields: {it.fields_present_ratio}
                            {it.ambiguous_identity ? " · Needs confirmation" : ""}
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {activeExtractedItem && (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-navy-900">
                        Original Invoice Evidence (Page {activeExtractedItem.page})
                      </span>
                      <span className="text-slate-500">
                        Completeness: {activeExtractedItem.fields_present_ratio}
                      </span>
                    </div>
                    <blockquote className="font-mono text-[11px] text-slate-700 border-l-2 border-accent-600 pl-2.5">
                      &ldquo;{activeExtractedItem.snippet}&rdquo;
                    </blockquote>
                    {activeExtractedItem.missing_fields.length > 0 && (
                      <div className="text-amber-800 pt-1">
                        Missing / uncertain fields: {activeExtractedItem.missing_fields.join(", ")}
                      </div>
                    )}
                  </div>
                )}

                <div className="grid sm:grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">Product Name *</label>
                    <input
                      required
                      value={form.product_name}
                      onChange={(e) => setForm({ ...form, product_name: e.target.value })}
                      className="input-field py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">Category *</label>
                    <select
                      value={form.category}
                      onChange={(e) => setForm({ ...form, category: e.target.value })}
                      className="input-field py-1.5 text-xs"
                    >
                      <option value="laptop">Laptop</option>
                      <option value="smartphone">Smartphone</option>
                      <option value="other">Other</option>
                    </select>
                  </div>
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">Brand</label>
                    <input
                      value={form.brand}
                      onChange={(e) => setForm({ ...form, brand: e.target.value })}
                      className="input-field py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">Model / SKU</label>
                    <input
                      value={form.model_number}
                      onChange={(e) => setForm({ ...form, model_number: e.target.value })}
                      className="input-field py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">Serial Number</label>
                    <input
                      value={form.serial_number}
                      onChange={(e) => setForm({ ...form, serial_number: e.target.value })}
                      className="input-field py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">Purchase Price (₹)</label>
                    <input
                      type="number"
                      min={0}
                      value={form.purchase_price}
                      onChange={(e) => setForm({ ...form, purchase_price: e.target.value })}
                      className="input-field py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">Warranty (if printed)</label>
                    <input
                      value={form.warranty}
                      onChange={(e) => setForm({ ...form, warranty: e.target.value })}
                      className="input-field py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">Seller / Shop Name</label>
                    <input
                      value={form.seller_name}
                      onChange={(e) => setForm({ ...form, seller_name: e.target.value })}
                      className="input-field py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">Seller GSTIN</label>
                    <input
                      value={form.gstin}
                      onChange={(e) => setForm({ ...form, gstin: e.target.value })}
                      className="input-field py-1.5 text-xs font-mono"
                    />
                  </div>
                  <div>
                    <label className="block font-medium text-slate-700 mb-1">Invoice Number &amp; Date</label>
                    <div className="flex gap-2">
                      <input
                        placeholder="INV-..."
                        value={form.invoice_number}
                        onChange={(e) => setForm({ ...form, invoice_number: e.target.value })}
                        className="input-field py-1.5 text-xs flex-1"
                      />
                      <input
                        type="date"
                        value={form.invoice_date}
                        onChange={(e) => setForm({ ...form, invoice_date: e.target.value })}
                        className="input-field py-1.5 text-xs w-36"
                      />
                    </div>
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">
                    Optional: Official Manufacturer Product URL (for cross-checking specs &amp; image)
                  </label>
                  <input
                    type="url"
                    value={form.manufacturer_url}
                    onChange={(e) => setForm({ ...form, manufacturer_url: e.target.value })}
                    placeholder="https://manufacturer.example.com/product-page"
                    className="input-field py-1.5 text-xs"
                  />
                </div>

                {(!form.brand.trim() || !form.model_number.trim()) && (
                  <label className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={form.confirm_ambiguous_identity}
                      onChange={(e) =>
                        setForm({ ...form, confirm_ambiguous_identity: e.target.checked })
                      }
                      className="mt-0.5 h-4 w-4 accent-accent-600"
                    />
                    <span>
                      Brand or Model Number is missing (ambiguous identity). Confirm that I want to
                      create the product profile anyway.
                    </span>
                  </label>
                )}

                <button type="submit" disabled={confirming} className="btn-primary w-full py-2.5">
                  {confirming ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" /> Creating Profile &amp; Verifying...
                    </>
                  ) : (
                    <>
                      <ShieldCheck className="h-4 w-4" /> Confirm &amp; Run VERIXA Verification
                    </>
                  )}
                </button>
              </form>
            )}
          </div>
        </div>

        {/* Past Private Invoices */}
        {pastInvoices.length > 0 && (
          <div className="card p-5 space-y-3">
            <h2 className="text-sm font-semibold text-navy-900">Your Uploaded Bills ({pastInvoices.length})</h2>
            <div className="divide-y divide-slate-100 text-xs">
              {pastInvoices.map((inv) => (
                <div key={inv.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-semibold text-navy-900">{inv.original_filename}</span>
                    <span className="text-slate-500 ml-2">
                      {formatDate(inv.created_at)} &middot; {inv.items.length} item(s)
                    </span>
                    <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                      {inv.status === "confirmed" ? (
                        <span className="inline-flex items-center gap-1 text-emerald-700">
                          <CheckCircle2 className="h-3 w-3" /> Confirmed
                        </span>
                      ) : (
                        inv.status.replace(/_/g, " ")
                      )}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {inv.analysis_id && (
                      <button
                        type="button"
                        onClick={() => router.push(`/results/${inv.analysis_id}`)}
                        className="btn-secondary py-1 px-2.5 text-xs"
                      >
                        View Report
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => api.downloadInvoice(inv.id, inv.original_filename)}
                      className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100"
                      title="Download original invoice"
                    >
                      <Download className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(inv.id)}
                      className="rounded-lg border border-red-200 p-1.5 text-red-600 hover:bg-red-50"
                      title="Delete invoice"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
