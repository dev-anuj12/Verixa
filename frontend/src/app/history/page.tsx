"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Download, ExternalLink, History, Loader2, RefreshCw, Search, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SampleBadge, StatusBadge } from "@/components/StatusBadge";
import { api, formatDate } from "@/lib/api";
import type { AnalysisListItem } from "@/lib/types";

export default function HistoryPage() {
  const [items, setItems] = useState<AnalysisListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const load = async () => {
    setLoading(true);
    try {
      setItems(await api.listHistory());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load history.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleDelete = async (id: number, name: string) => {
    if (!window.confirm(`Delete verification analysis for "${name}" (#${id}) and all linked findings?`)) {
      return;
    }
    setBusyId(id);
    try {
      await api.deleteAnalysis(id);
      setItems((prev) => prev.filter((x) => x.id !== id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Delete failed.");
    } finally {
      setBusyId(null);
    }
  };

  const handleRerun = async (id: number) => {
    setBusyId(id);
    try {
      await api.rerunVerification(id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Re-run failed.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <AppShell
      title="Analysis History"
      subtitle="Inspect, re-run, export PDF reports, or delete previous product verifications"
      actions={
        <Link href="/verify" className="btn-primary">
          New Verification
        </Link>
      }
    >
      {error && (
        <div className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="card p-12 flex justify-center text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin mr-2 text-accent-600" /> Loading history...
        </div>
      ) : items.length === 0 ? (
        <div className="card p-12 text-center space-y-3">
          <History className="h-8 w-8 text-slate-400 mx-auto" />
          <h2 className="text-base font-semibold text-navy-900">No verification history yet</h2>
          <Link href="/verify" className="btn-primary">
            Verify Your First Product
          </Link>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="card p-3.5 flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
            <div className="relative flex-1">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search history by product name, brand, or model..."
                className="input-field pl-9 text-xs"
              />
            </div>
            <select
              aria-label="Filter history by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="input-field sm:w-44 text-xs"
            >
              <option value="all">All Statuses</option>
              <option value="complete">Complete</option>
              <option value="failed">Failed</option>
              <option value="queued">Queued / Running</option>
            </select>
          </div>
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-5 py-3">Product</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Sources</th>
                  <th className="px-4 py-3">Completeness</th>
                  <th className="px-4 py-3">Conflicts</th>
                  <th className="px-4 py-3">Created</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items
                  .filter((item) => {
                    if (statusFilter !== "all" && item.status !== statusFilter) return false;
                    const q = searchQuery.trim().toLowerCase();
                    if (!q) return true;
                    return (
                      item.product_name.toLowerCase().includes(q) ||
                      (item.brand || "").toLowerCase().includes(q) ||
                      (item.model_number || "").toLowerCase().includes(q)
                    );
                  })
                  .map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-2 flex-wrap">
                        <Link
                          href={`/results/${item.id}`}
                          className="font-semibold text-navy-900 hover:text-accent-600"
                        >
                          {item.product_name}
                        </Link>
                        {item.is_sample && <SampleBadge />}
                      </div>
                      <div className="text-xs text-slate-500">
                        #{item.id} &middot; {item.model_number || "Model Not available"} &middot; {item.category}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={item.status} />
                    </td>
                    <td className="px-4 py-3.5 text-slate-700">{item.sources_count}</td>
                    <td className="px-4 py-3.5 font-medium text-navy-900">
                      {item.completeness_pct != null ? `${Math.round(item.completeness_pct)}%` : "Not available"}
                    </td>
                    <td className="px-4 py-3.5">
                      <span className={item.conflicts_count > 0 ? "text-red-700 font-semibold" : "text-slate-600"}>
                        {item.conflicts_count}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-500 whitespace-nowrap">
                      {formatDate(item.created_at)}
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center justify-end gap-1.5">
                        <Link
                          href={`/results/${item.id}`}
                          className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 hover:text-navy-900"
                          title="Open results"
                        >
                          <ExternalLink className="h-4 w-4" />
                        </Link>
                        <button
                          type="button"
                          onClick={() => handleRerun(item.id)}
                          disabled={busyId === item.id}
                          className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 hover:text-navy-900 disabled:opacity-40"
                          title="Re-run verification"
                        >
                          <RefreshCw className={`h-4 w-4 ${busyId === item.id ? "animate-spin" : ""}`} />
                        </button>
                        {item.status === "complete" && (
                          <button
                            type="button"
                            onClick={() =>
                              api
                                .downloadReport(item.id)
                                .catch((e) => setError(e instanceof Error ? e.message : "Download failed."))
                            }
                            className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 hover:text-accent-600"
                            title="Download PDF report"
                          >
                            <Download className="h-4 w-4" />
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => handleDelete(item.id, item.product_name)}
                          disabled={busyId === item.id}
                          className="rounded-lg border border-red-200 p-1.5 text-red-600 hover:bg-red-50 disabled:opacity-40"
                          title="Delete analysis"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        </div>
      )}
    </AppShell>
  );
}
