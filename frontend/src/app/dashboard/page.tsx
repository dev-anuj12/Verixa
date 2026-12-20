"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Database,
  HelpCircle,
  Loader2,
  Plus,
  SearchCheck,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SampleBadge, StatusBadge } from "@/components/StatusBadge";
import { api, formatDate } from "@/lib/api";
import type { DashboardStats } from "@/lib/types";

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loadingSamples, setLoadingSamples] = useState(false);

  const loadStats = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.dashboardStats();
      setStats(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load dashboard stats.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStats();
  }, []);

  const handleLoadSamples = async () => {
    setLoadingSamples(true);
    setError(null);
    try {
      await api.loadSamples();
      await loadStats();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load sample data.");
    } finally {
      setLoadingSamples(false);
    }
  };

  const hasData = (stats?.products_analyzed ?? 0) > 0;
  const nonZeroClaims = (stats?.claim_breakdown ?? []).filter((d) => d.value > 0);

  return (
    <AppShell
      title="Dashboard"
      subtitle="Live verification metrics aggregated directly from SQL records"
      actions={
        <Link href="/verify" className="btn-primary">
          <Plus className="h-4 w-4" />
          Verify Product
        </Link>
      }
    >
      {error && (
        <div className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {/* Quick Actions */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
        <Link
          href="/explore"
          className="card p-3.5 hover:border-accent-500 transition flex items-center justify-between gap-2"
        >
          <div>
            <div className="text-xs font-semibold text-navy-900">Explore Products</div>
            <div className="text-[11px] text-slate-500">Search &amp; compare listings</div>
          </div>
          <ArrowRight className="h-4 w-4 text-accent-600 shrink-0" />
        </Link>
        <Link
          href="/verify"
          className="card p-3.5 hover:border-accent-500 transition flex items-center justify-between gap-2"
        >
          <div>
            <div className="text-xs font-semibold text-navy-900">Verify a Product</div>
            <div className="text-[11px] text-slate-500">Submit URL or datasheet</div>
          </div>
          <ArrowRight className="h-4 w-4 text-accent-600 shrink-0" />
        </Link>
        <Link
          href="/compare"
          className="card p-3.5 hover:border-accent-500 transition flex items-center justify-between gap-2"
        >
          <div>
            <div className="text-xs font-semibold text-navy-900">Compare Products</div>
            <div className="text-[11px] text-slate-500">Side-by-side verification</div>
          </div>
          <ArrowRight className="h-4 w-4 text-accent-600 shrink-0" />
        </Link>
        <Link
          href="/reports"
          className="card p-3.5 hover:border-accent-500 transition flex items-center justify-between gap-2"
        >
          <div>
            <div className="text-xs font-semibold text-navy-900">View Reports</div>
            <div className="text-[11px] text-slate-500">Download PDF reports</div>
          </div>
          <ArrowRight className="h-4 w-4 text-accent-600 shrink-0" />
        </Link>
      </div>

      {loading ? (
        <div className="card p-16 flex flex-col items-center justify-center text-slate-500">
          <Loader2 className="h-6 w-6 animate-spin text-accent-600 mb-3" />
          <span className="text-sm">Loading dashboard metrics...</span>
        </div>
      ) : !hasData ? (
        <div className="card p-12 text-center space-y-4">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-500">
            <SearchCheck className="h-6 w-6" />
          </div>
          <h2 className="text-lg font-semibold text-navy-900">No products analyzed yet</h2>
          <p className="text-sm text-slate-600 max-w-md mx-auto">
            Submit a product URL, upload manufacturer datasheets or seller brochures, and
            VERIXA will extract the product image, details, and evidence-backed findings.
          </p>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <Link href="/verify" className="btn-primary">
              <Plus className="h-4 w-4" /> Verify Your First Product
            </Link>
            <button
              type="button"
              onClick={handleLoadSamples}
              disabled={loadingSamples}
              className="btn-secondary"
            >
              {loadingSamples ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Loading demo...
                </>
              ) : (
                <>
                  <Database className="h-4 w-4" /> Load Judge Demo Dataset
                </>
              )}
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          {/* KPI Grid */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="card p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Products Analyzed</span>
                <SearchCheck className="h-4 w-4 text-accent-600" />
              </div>
              <div className="mt-2 text-3xl font-bold text-navy-900">
                {stats?.products_analyzed}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {stats?.completed_analyses} completed
              </div>
            </div>

            <div className="card p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Supported Claims</span>
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              </div>
              <div className="mt-2 text-3xl font-bold text-emerald-700">
                {stats?.supported_claims}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {stats?.contradicted_claims} contradicted
              </div>
            </div>

            <div className="card p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Conflicts Found</span>
                <AlertTriangle className="h-4 w-4 text-red-600" />
              </div>
              <div className="mt-2 text-3xl font-bold text-red-700">
                {stats?.conflicts_found}
              </div>
              <div className="mt-1 text-xs text-slate-500">Across matching variants</div>
            </div>

            <div className="card p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Missing Fields</span>
                <HelpCircle className="h-4 w-4 text-slate-500" />
              </div>
              <div className="mt-2 text-3xl font-bold text-navy-900">
                {stats?.missing_fields}
              </div>
              <div className="mt-1 text-xs text-slate-500">Never marked contradicted</div>
            </div>
          </div>

          {/* Charts */}
          <div className="grid lg:grid-cols-12 gap-6">
            <div className="card p-6 lg:col-span-7">
              <h2 className="text-base font-semibold text-navy-900 mb-1">
                Specification Status Breakdown
              </h2>
              <p className="text-xs text-slate-500 mb-4">
                Aggregated across all verified specification checks
              </p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stats?.status_breakdown ?? []} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: "#475569" }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "#475569" }} />
                    <Tooltip />
                    <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                      {(stats?.status_breakdown ?? []).map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-6 lg:col-span-5">
              <h2 className="text-base font-semibold text-navy-900 mb-1">
                Claim Verification Results
              </h2>
              <p className="text-xs text-slate-500 mb-4">
                Supported, contradicted, and unverified claims
              </p>
              {nonZeroClaims.length === 0 ? (
                <div className="h-64 flex items-center justify-center text-sm text-slate-500">
                  No claims extracted yet.
                </div>
              ) : (
                <div className="h-64 flex flex-col">
                  <div className="flex-1">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={nonZeroClaims}
                          dataKey="value"
                          nameKey="name"
                          cx="50%"
                          cy="50%"
                          innerRadius={52}
                          outerRadius={80}
                          paddingAngle={3}
                        >
                          {nonZeroClaims.map((entry) => (
                            <Cell key={entry.name} fill={entry.color} />
                          ))}
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="flex flex-wrap justify-center gap-4 text-xs text-slate-600 pt-2">
                    {(stats?.claim_breakdown ?? []).map((item) => (
                      <div key={item.name} className="flex items-center gap-1.5">
                        <span
                          className="h-2.5 w-2.5 rounded-full"
                          style={{ backgroundColor: item.color }}
                        />
                        <span>
                          {item.name}: <strong>{item.value}</strong>
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Recent Analyses */}
          <div className="card overflow-hidden">
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
              <h2 className="text-base font-semibold text-navy-900">Recent Analyses</h2>
              <Link
                href="/history"
                className="text-xs font-medium text-accent-600 hover:underline inline-flex items-center gap-1"
              >
                View all <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-6 py-3">Product</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Completeness</th>
                    <th className="px-4 py-3">Conflicts</th>
                    <th className="px-4 py-3">Claims (S/C/U)</th>
                    <th className="px-4 py-3">Analyzed</th>
                    <th className="px-6 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(stats?.recent_analyses ?? []).map((row) => (
                    <tr key={row.id} className="hover:bg-slate-50/70">
                      <td className="px-6 py-3.5">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-semibold text-navy-900">{row.product_name}</span>
                          {row.is_sample && <SampleBadge />}
                        </div>
                        <div className="text-xs text-slate-500">
                          {row.model_number || "Model Not available"} &middot; {row.category}
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge status={row.status} />
                      </td>
                      <td className="px-4 py-3.5 font-medium text-navy-900">
                        {row.completeness_pct != null ? `${Math.round(row.completeness_pct)}%` : "Not available"}
                      </td>
                      <td className="px-4 py-3.5">
                        <span className={row.conflicts_count > 0 ? "text-red-700 font-semibold" : "text-slate-600"}>
                          {row.conflicts_count}
                        </span>
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-700">
                        <span className="text-emerald-700 font-semibold">{row.supported_claims_count}</span>
                        {" / "}
                        <span className="text-red-700 font-semibold">{row.contradicted_claims_count}</span>
                        {" / "}
                        <span className="text-amber-700 font-semibold">{row.unverified_claims_count}</span>
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-500 whitespace-nowrap">
                        {formatDate(row.created_at)}
                      </td>
                      <td className="px-6 py-3.5 text-right">
                        <Link
                          href={`/results/${row.id}`}
                          className="text-xs font-medium text-accent-600 hover:underline"
                        >
                          Open →
                        </Link>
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
