"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { GitCompareArrows, Loader2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ModeBadge, SampleBadge, StatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";
import type { AnalysisListItem, CompareResponse } from "@/lib/types";

export default function ComparePage() {
  const [analyses, setAnalyses] = useState<AnalysisListItem[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listHistory()
      .then((rows) => {
        const done = rows.filter((r) => r.status === "complete");
        setAnalyses(done);
        if (done.length >= 2) {
          setSelected([done[0].id, done[1].id]);
        }
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load analyses."))
      .finally(() => setLoading(false));
  }, []);

  const toggle = (id: number) => {
    setSelected((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 3) return prev;
      return [...prev, id];
    });
  };

  const runCompare = async () => {
    if (selected.length < 2 || selected.length > 3) {
      setError("Select 2 or 3 completed analyses to compare.");
      return;
    }
    setComparing(true);
    setError(null);
    try {
      const res = await api.compare(selected);
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Comparison failed.");
    } finally {
      setComparing(false);
    }
  };

  return (
    <AppShell
      title="Compare Products"
      subtitle="Side-by-side comparison of 2–3 verified products on identical parameters"
    >
      {error && (
        <div className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="card p-12 flex justify-center text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin mr-2 text-accent-600" /> Loading completed analyses...
        </div>
      ) : analyses.length < 2 ? (
        <div className="card p-12 text-center space-y-3">
          <GitCompareArrows className="h-8 w-8 text-slate-400 mx-auto" />
          <h2 className="text-base font-semibold text-navy-900">
            At least 2 completed analyses are needed to compare
          </h2>
          <p className="text-sm text-slate-600">
            Load the sample dataset (Aero 14 &amp; Zenith Pro 15) or verify two products first.
          </p>
          <Link href="/verify?sample=1" className="btn-primary">
            Go to Verify Product
          </Link>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Selector Card */}
          <div className="card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-navy-900">
                  Select 2–3 Products ({selected.length}/3 selected)
                </h2>
                <p className="text-xs text-slate-500">
                  Every product is evaluated on the exact same parameter set. Absent values show &ldquo;Not available&rdquo;.
                </p>
              </div>
              <button
                type="button"
                onClick={runCompare}
                disabled={selected.length < 2 || comparing}
                className="btn-primary"
              >
                {comparing ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" /> Comparing...
                  </>
                ) : (
                  <>
                    <GitCompareArrows className="h-4 w-4" /> Run Comparison
                  </>
                )}
              </button>
            </div>

            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {analyses.map((a) => {
                const isSel = selected.includes(a.id);
                return (
                  <button
                    key={a.id}
                    type="button"
                    onClick={() => toggle(a.id)}
                    className={`text-left rounded-xl border p-4 transition ${
                      isSel
                        ? "border-accent-600 bg-accent-50/50 ring-1 ring-accent-600"
                        : "border-slate-200 bg-white hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-semibold text-sm text-navy-900">
                        {a.product_name}
                      </span>
                      {a.is_sample && <SampleBadge />}
                    </div>
                    <div className="text-xs text-slate-500 mt-1">
                      #{a.id} &middot; {a.model_number || "Model Not available"} &middot;{" "}
                      {a.completeness_pct != null ? `${Math.round(a.completeness_pct)}%` : "N/A"} complete
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Comparison Matrix */}
          {result && (
            <div className="space-y-6">
              <div className="card p-6 space-y-2.5">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <h2 className="text-base font-semibold text-navy-900">
                    Evidence-Based Comparison Summary
                  </h2>
                  <ModeBadge mode={result.mode} />
                </div>
                <p className="text-sm text-slate-700 leading-relaxed">
                  {result.explanation_text}
                </p>
              </div>

              <div className="card overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-navy-900 text-white text-left">
                      <tr>
                        <th className="px-5 py-3.5 font-semibold w-52">Parameter</th>
                        {result.products.map((p) => (
                          <th key={p.analysis_id} className="px-5 py-3.5 font-semibold">
                            <div className="flex items-center gap-2 flex-wrap">
                              <span>{p.product_name}</span>
                              {p.is_sample && (
                                <span className="rounded bg-amber-300/20 border border-amber-300/40 px-1.5 py-0.5 text-[10px] font-medium text-amber-200">
                                  Sample data
                                </span>
                              )}
                            </div>
                            <div className="text-xs font-normal text-slate-300 mt-0.5">
                              {p.model_number || "Model Not available"}
                            </div>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {result.rows.map((row) => (
                        <tr
                          key={row.parameter}
                          className={row.group === "verification" ? "bg-slate-50/70" : "bg-white"}
                        >
                          <td className="px-5 py-3 font-medium text-navy-900">
                            {row.label}
                          </td>
                          {row.values.map((v) => (
                            <td key={v.analysis_id} className="px-5 py-3">
                              <div className="flex items-center justify-between gap-2 flex-wrap">
                                <span
                                  className={
                                    v.value === "Not available"
                                      ? "italic text-slate-400"
                                      : "font-medium text-navy-900"
                                  }
                                >
                                  {v.value}
                                </span>
                                {v.status !== "METRIC" && <StatusBadge status={v.status} />}
                              </div>
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
