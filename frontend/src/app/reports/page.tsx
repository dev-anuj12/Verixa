"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Download, FileBarChart2, Loader2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SampleBadge } from "@/components/StatusBadge";
import { api, formatDate } from "@/lib/api";
import type { AnalysisListItem } from "@/lib/types";

export default function ReportsPage() {
  const [items, setItems] = useState<AnalysisListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listHistory()
      .then((rows) => setItems(rows.filter((r) => r.status === "complete")))
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load reports."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell
      title="Reports"
      subtitle="Exportable evidence-referenced PDF verification reports generated via ReportLab"
    >
      {error && (
        <div className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="card p-12 flex justify-center text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin mr-2 text-accent-600" /> Loading available reports...
        </div>
      ) : items.length === 0 ? (
        <div className="card p-12 text-center space-y-3">
          <FileBarChart2 className="h-8 w-8 text-slate-400 mx-auto" />
          <h2 className="text-base font-semibold text-navy-900">No completed reports yet</h2>
          <Link href="/verify" className="btn-primary">
            Verify a Product
          </Link>
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {items.map((item) => (
            <div key={item.id} className="card p-5 flex flex-col justify-between gap-4">
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent-50 text-accent-600 border border-accent-100">
                    <FileBarChart2 className="h-5 w-5" />
                  </div>
                  {item.is_sample && <SampleBadge />}
                </div>
                <h3 className="text-base font-semibold text-navy-900">{item.product_name}</h3>
                <div className="text-xs text-slate-500">
                  Report #{item.id} &middot; {formatDate(item.completed_at || item.created_at)}
                </div>
                <div className="grid grid-cols-2 gap-2 pt-2 text-xs">
                  <div className="rounded bg-slate-50 border border-slate-200 px-2.5 py-1.5">
                    Completeness:{" "}
                    <strong>
                      {item.completeness_pct != null ? `${Math.round(item.completeness_pct)}%` : "N/A"}
                    </strong>
                  </div>
                  <div className="rounded bg-slate-50 border border-slate-200 px-2.5 py-1.5">
                    Conflicts: <strong>{item.conflicts_count}</strong>
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-2 pt-2 border-t border-slate-100">
                <Link href={`/results/${item.id}`} className="btn-secondary flex-1 py-2 text-xs">
                  View Online
                </Link>
                <button
                  type="button"
                  onClick={() =>
                    api
                      .downloadReport(item.id)
                      .catch((e) => setError(e instanceof Error ? e.message : "Download failed."))
                  }
                  className="btn-primary flex-1 py-2 text-xs"
                >
                  <Download className="h-3.5 w-3.5" /> PDF
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </AppShell>
  );
}
