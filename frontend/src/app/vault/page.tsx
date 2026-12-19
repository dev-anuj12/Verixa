"use client";

import React, { useEffect, useState } from "react";
import { Download, FolderLock, Loader2, Trash2, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SampleBadge } from "@/components/StatusBadge";
import { api, formatDate } from "@/lib/api";
import type { VaultItemOut } from "@/lib/types_v2";

const ITEM_TYPES = [
  { value: "", label: "All Types" },
  { value: "report_pdf", label: "PDF Reports" },
  { value: "snapshot", label: "Ledger Snapshots" },
  { value: "invoice", label: "Invoices" },
  { value: "warranty_doc", label: "Warranty Docs" },
  { value: "source_evidence", label: "Source Evidence" },
  { value: "other", label: "Other" },
];

export default function VaultPage() {
  const [items, setItems] = useState<VaultItemOut[]>([]);
  const [filterType, setFilterType] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [itemType, setItemType] = useState("invoice");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  const load = async (type = filterType) => {
    setLoading(true);
    try {
      const res = await api.listVault(type || undefined);
      setItems(res.items);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load Evidence Vault.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(filterType);
  }, [filterType]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !title.trim()) return;
    setUploading(true);
    setError(null);
    try {
      await api.uploadVault({ title: title.trim(), item_type: itemType, file });
      setTitle("");
      setFile(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm("Delete this item from your Evidence Vault?")) return;
    try {
      await api.deleteVault(id);
      setItems((prev) => prev.filter((x) => x.id !== id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Delete failed.");
    }
  };

  return (
    <AppShell
      title="Evidence Vault"
      subtitle="Owner-scoped storage for invoices, warranty documents, snapshots, and generated PDF reports"
    >
      {error && (
        <div className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Upload Form */}
        <form onSubmit={handleUpload} className="lg:col-span-4 card p-5 space-y-4 h-fit">
          <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
            <Upload className="h-4 w-4 text-accent-600" />
            Save Document to Vault
          </h2>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Title *</label>
            <input
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Aero 14 Purchase Invoice"
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Document Type</label>
            <select
              value={itemType}
              onChange={(e) => setItemType(e.target.value)}
              className="input-field"
            >
              <option value="invoice">Invoice</option>
              <option value="warranty_doc">Warranty Document</option>
              <option value="source_evidence">Source Evidence</option>
              <option value="other">Other</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              File (PDF, DOCX, TXT, CSV, JSON, PNG, JPG) *
            </label>
            <input
              type="file"
              required
              accept=".pdf,.docx,.txt,.csv,.json,.png,.jpg,.jpeg"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-navy-900 hover:file:bg-slate-200"
            />
          </div>
          <button type="submit" disabled={uploading || !file} className="btn-primary w-full">
            {uploading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" /> Saving...
              </>
            ) : (
              "Store in Vault"
            )}
          </button>
        </form>

        {/* List */}
        <div className="lg:col-span-8 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-sm font-semibold text-navy-900">
              Vault Items ({items.length})
            </div>
            <select
              value={filterType}
              onChange={(e) => setFilterType(e.target.value)}
              className="input-field py-1.5 text-xs w-44"
            >
              {ITEM_TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          {loading ? (
            <div className="card p-12 flex justify-center text-slate-500 text-sm">
              <Loader2 className="h-4 w-4 animate-spin mr-2 text-accent-600" />
              Loading vault...
            </div>
          ) : items.length === 0 ? (
            <div className="card p-12 text-center space-y-2">
              <FolderLock className="h-8 w-8 text-slate-400 mx-auto" />
              <div className="text-sm font-semibold text-navy-900">Vault is empty</div>
              <p className="text-xs text-slate-500">
                Snapshots and downloaded PDF reports are saved here automatically, or upload invoices and warranty cards on the left.
              </p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {items.map((item) => (
                <div key={item.id} className="card p-4 flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0 space-y-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-semibold text-sm text-navy-900">{item.title}</span>
                      <span className="rounded-full bg-slate-100 border border-slate-200 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                        {item.item_type.replace("_", " ")}
                      </span>
                      {item.is_sample && <SampleBadge />}
                    </div>
                    <div className="text-xs text-slate-500">
                      {item.product_name ? `${item.product_name} · ` : ""}
                      {formatDate(item.created_at)}
                      {item.sha256_hash ? (
                        <span className="font-mono ml-2 text-[11px] text-slate-400">
                          sha256: {item.sha256_hash.slice(0, 12)}…
                        </span>
                      ) : null}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {item.has_file && (
                      <button
                        type="button"
                        onClick={() =>
                          api
                            .downloadVaultItem(item.id, item.original_filename || `vault_${item.id}`)
                            .catch((e) => setError(e instanceof Error ? e.message : "Download failed."))
                        }
                        className="btn-secondary py-1.5 px-2.5 text-xs"
                      >
                        <Download className="h-3.5 w-3.5" /> Download
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleDelete(item.id)}
                      className="rounded-lg border border-red-200 p-1.5 text-red-600 hover:bg-red-50"
                      title="Delete vault item"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
