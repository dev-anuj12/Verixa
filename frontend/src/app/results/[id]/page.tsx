"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  HelpCircle,
  Loader2,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EvidencePanel } from "@/components/EvidencePanel";
import { ProductOverviewCard } from "@/components/ProductOverviewCard";
import { getStoredLocale, UI_COPY } from "@/lib/i18n";
import { SampleBadge, StatusBadge } from "@/components/StatusBadge";
import {
  ComplaintsPanel,
  ConditionsPanel,
  IdentityPanel,
  LedgerPanel,
  LimitationsAndCertsPanel,
  NetworkPanel,
  StepsPanel,
} from "@/components/V2ResultPanels";
import { api } from "@/lib/api";
import type { AnalysisDetail } from "@/lib/types";

export default function ResultsPage() {
  const params = useParams();
  const id = Number(params.id);

  const [data, setData] = useState<AnalysisDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [rerunning, setRerunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<
    | "overview"
    | "specs"
    | "conflicts"
    | "missing"
    | "claims"
    | "sources"
    | "identity"
    | "ledger"
    | "conditions"
    | "network"
    | "limitations"
    | "complaints"
    | "steps"
  >("overview");

  const fetchDetail = useCallback(async () => {
    if (!id || Number.isNaN(id)) {
      setError("Invalid analysis ID.");
      setLoading(false);
      return;
    }
    try {
      const detail = await api.getAnalysis(id);
      setData(detail);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load verification results.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchDetail();
  }, [fetchDetail]);

  // Poll if job is still running
  useEffect(() => {
    if (!data) return;
    if (data.status === "complete" || data.status === "failed") return;
    const t = setInterval(fetchDetail, 1000);
    return () => clearInterval(t);
  }, [data, fetchDetail]);

  const handleRerun = async () => {
    if (!data) return;
    setRerunning(true);
    setError(null);
    try {
      const updated = await api.rerunVerification(data.id);
      setData(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to re-run verification.");
    } finally {
      setRerunning(false);
    }
  };

  if (loading) {
    return (
      <AppShell title="Verification Results">
        <div className="card p-16 flex flex-col items-center text-slate-500">
          <Loader2 className="h-6 w-6 animate-spin text-accent-600 mb-3" />
          <span className="text-sm">Loading verification findings...</span>
        </div>
      </AppShell>
    );
  }

  if (error || !data) {
    return (
      <AppShell title="Verification Results">
        <div className="card p-8 text-center space-y-3">
          <ShieldAlert className="h-8 w-8 text-red-600 mx-auto" />
          <div className="text-base font-semibold text-navy-900">
            {error || "Analysis not found"}
          </div>
          <Link href="/history" className="btn-secondary">
            <ArrowLeft className="h-4 w-4" /> Back to History
          </Link>
        </div>
      </AppShell>
    );
  }

  const specChecks = data.verification_results.filter((v) => v.result_type === "spec_check");
  const conflicts = specChecks.filter((v) => v.status === "CONFLICTING");
  const missing = data.verification_results.filter((v) => v.result_type === "missing_field");
  const failedSources = data.sources.filter((s) => s.fetch_status === "failed");

  const tabs = [
    { key: "overview", label: "Overview" },
    { key: "identity", label: "Identity" },
    { key: "specs", label: `Specs (${specChecks.length})` },
    { key: "conflicts", label: `Conflicts (${conflicts.length})` },
    { key: "missing", label: `Missing (${missing.length})` },
    { key: "claims", label: `Claims (${data.claims.length})` },
    { key: "network", label: "Network" },
    { key: "conditions", label: "Conditions" },
    { key: "ledger", label: "Ledger" },
    { key: "limitations", label: "Limitations & Certs" },
    { key: "complaints", label: "Complaints" },
    { key: "sources", label: `Sources (${data.sources.length})` },
    { key: "steps", label: "Analysis Steps" },
  ] as const;

  return (
    <AppShell
      title={data.product_name}
      subtitle={`${data.brand || "Brand Not available"} · Model: ${data.model_number || "Not available"} · ${data.category}`}
      actions={
        <>
          <button
            type="button"
            onClick={handleRerun}
            disabled={rerunning || (data.status !== "complete" && data.status !== "failed")}
            className="btn-secondary"
          >
            <RefreshCw className={`h-4 w-4 ${rerunning ? "animate-spin" : ""}`} />
            Re-run
          </button>
          {data.status === "complete" && (
            <button
              type="button"
              onClick={() =>
                api
                  .downloadReport(data.id)
                  .catch((e) => setError(e instanceof Error ? e.message : "PDF download failed."))
              }
              className="btn-primary"
            >
              <Download className="h-4 w-4" />
              Download PDF
            </button>
          )}
        </>
      }
    >
      {data.status !== "complete" && data.status !== "failed" && (
        <div className="mb-6 card p-5 border-blue-200 bg-blue-50/50 flex items-center gap-3 text-sm text-navy-900">
          <Loader2 className="h-5 w-5 animate-spin text-accent-600 shrink-0" />
          <div>
            <div className="font-semibold">Verification in progress ({data.status})</div>
            <div className="text-xs text-slate-600">{data.progress_message}</div>
          </div>
        </div>
      )}

      {data.error_message && (
        <div className="mb-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {data.error_message}
        </div>
      )}

      {failedSources.length > 0 && (
        <div className="mb-6 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <div className="font-semibold mb-1">
            {failedSources.length} source(s) failed to fetch and were excluded from verification:
          </div>
          <ul className="list-disc pl-5 text-xs space-y-0.5">
            {failedSources.map((s) => (
              <li key={s.id}>
                <strong>{s.title}</strong>: {s.fetch_error}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Top Product Overview with Image/Gallery & Extracted Details */}
      <ProductOverviewCard data={data} onImageUploaded={fetchDetail} />

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 mb-4">
        <span>
          Freshness threshold: <strong className="text-slate-700">{data.freshness_threshold_days} days</strong>
        </span>
        {data.dropped_ungrounded_count > 0 && (
          <span>
            Evidence guard dropped {data.dropped_ungrounded_count} ungrounded snippet(s)
          </span>
        )}
      </div>

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 mb-6">
        <div className="card p-4">
          <div className="text-[11px] font-medium text-slate-500 uppercase">Completeness</div>
          <div className="text-2xl font-bold text-navy-900 mt-1">
            {data.completeness_pct != null ? `${Math.round(data.completeness_pct)}%` : "Not available"}
          </div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium text-slate-500 uppercase">Conflicts</div>
          <div className="text-2xl font-bold text-red-700 mt-1">{data.conflicts_count}</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium text-slate-500 uppercase">Missing</div>
          <div className="text-2xl font-bold text-slate-700 mt-1">{data.missing_fields_count}</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium text-slate-500 uppercase">Supported</div>
          <div className="text-2xl font-bold text-emerald-700 mt-1">
            {data.supported_claims_count}
          </div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium text-slate-500 uppercase">Contradicted</div>
          <div className="text-2xl font-bold text-red-700 mt-1">
            {data.contradicted_claims_count}
          </div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium text-slate-500 uppercase">Unverified</div>
          <div className="text-2xl font-bold text-amber-700 mt-1">
            {data.unverified_claims_count}
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="border-b border-slate-200 mb-6 flex overflow-x-auto gap-1">
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition ${
              tab === t.key
                ? "border-accent-600 text-accent-600"
                : "border-transparent text-slate-500 hover:text-navy-900"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB: Overview */}
      {tab === "overview" && (
        <div className="space-y-6">
          <div className="card p-6 space-y-3">
            <h2 className="text-base font-semibold text-navy-900">Consumer Summary</h2>
            <p className="text-sm text-slate-700 leading-relaxed">
              {data.explanation_text || "Summary not available yet."}
            </p>
            {data.dropped_ungrounded_count > 0 && (
              <div className="text-xs text-slate-500 pt-1">
                Evidence guard dropped {data.dropped_ungrounded_count} extracted item(s) whose snippets could not be matched verbatim in source text.
              </div>
            )}
          </div>

          <div className="card p-5 space-y-2.5">
            <h3 className="text-sm font-semibold text-navy-900">
              How to Read These Verification Results
            </h3>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
              {(["Supported", "Contradicted", "Unverified", "CONFLICTING", "MISSING"] as const).map(
                (st) => (
                  <div key={st} className="rounded-lg border border-slate-200 bg-slate-50/70 p-2.5">
                    <div className="font-semibold text-navy-900">{st.replace("_", " ")}</div>
                    <div className="text-slate-600 mt-0.5">
                      {UI_COPY[getStoredLocale()].statusHelp[st]}
                    </div>
                  </div>
                )
              )}
            </div>
          </div>

          {data.provenance_layers && (
            <div className="card p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-navy-900">
                  Source Provenance &amp; Proof Boundary
                </h3>
                <span className="text-[11px] text-slate-500">
                  Information completeness ({data.completeness_pct != null ? `${Math.round(data.completeness_pct)}%` : "N/A"}) is separate from claim verification confidence
                </span>
              </div>
              <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
                  <div className="font-semibold text-slate-700">Invoice Extracted</div>
                  <div className="text-slate-600 mt-1">
                    {data.provenance_layers.invoice_extracted?.length
                      ? data.provenance_layers.invoice_extracted.join(", ")
                      : "None"}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
                  <div className="font-semibold text-slate-700">Seller Reported</div>
                  <div className="text-slate-600 mt-1">
                    {data.provenance_layers.seller_reported?.length
                      ? data.provenance_layers.seller_reported.join(", ")
                      : "None"}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
                  <div className="font-semibold text-slate-700">Manufacturer Reported</div>
                  <div className="text-slate-600 mt-1">
                    {data.provenance_layers.manufacturer_reported?.length
                      ? data.provenance_layers.manufacturer_reported.join(", ")
                      : "None"}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
                  <div className="font-semibold text-slate-700">Independently Verified</div>
                  <div className="text-slate-600 mt-1">
                    {data.provenance_layers.independently_verified?.length
                      ? data.provenance_layers.independently_verified.join(", ")
                      : "None"}
                  </div>
                </div>
              </div>
              {data.provenance_layers.note && (
                <p className="text-xs text-slate-500">{data.provenance_layers.note}</p>
              )}
            </div>
          )}

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="card p-6 space-y-3">
              <h3 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-red-600" />
                Key Attention Items
              </h3>
              {conflicts.length === 0 &&
              data.contradicted_claims_count === 0 &&
              missing.length === 0 ? (
                <div className="text-sm text-emerald-700 flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4" />
                  No conflicts, contradicted claims, or missing required fields found.
                </div>
              ) : (
                <ul className="space-y-2.5 text-sm">
                  {conflicts.map((c) => (
                    <li
                      key={c.id}
                      className="rounded-lg border border-red-200 bg-red-50/70 p-3 flex items-start justify-between gap-3"
                    >
                      <div>
                        <div className="font-semibold text-navy-900">{c.label}</div>
                        <div className="text-xs text-slate-700 mt-0.5">{c.reason}</div>
                      </div>
                      <StatusBadge status={c.status} />
                    </li>
                  ))}
                  {data.claims
                    .filter((c) => c.status === "Contradicted")
                    .map((cl) => (
                      <li
                        key={cl.id}
                        className="rounded-lg border border-red-200 bg-red-50/70 p-3 flex items-start justify-between gap-3"
                      >
                        <div>
                          <div className="font-semibold text-navy-900">&ldquo;{cl.claim_text}&rdquo;</div>
                          <div className="text-xs text-slate-700 mt-0.5">{cl.reason}</div>
                        </div>
                        <StatusBadge status={cl.status} />
                      </li>
                    ))}
                  {missing.map((m) => (
                    <li
                      key={m.id}
                      className="rounded-lg border border-slate-200 bg-slate-50 p-3 flex items-start justify-between gap-3"
                    >
                      <div>
                        <div className="font-semibold text-navy-900">{m.label}</div>
                        <div className="text-xs text-slate-600 mt-0.5">
                          Not available in verified sources (never treated as contradicted).
                        </div>
                      </div>
                      <StatusBadge status="MISSING" />
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card p-6 space-y-3">
              <h3 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-accent-600" />
                Recommendations Before Buying
              </h3>
              {data.recommendations.length === 0 ? (
                <p className="text-sm text-slate-500">No recommendations available.</p>
              ) : (
                <ul className="space-y-2.5 text-sm text-slate-700">
                  {data.recommendations.map((rec, i) => (
                    <li key={i} className="flex items-start gap-2.5">
                      <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-accent-600 shrink-0" />
                      <span>{rec}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB: Specs */}
      {tab === "specs" && (
        <div className="space-y-4">
          {specChecks.length === 0 ? (
            <div className="card p-10 text-center text-sm text-slate-500">
              No specifications extracted from the verified sources.
            </div>
          ) : (
            specChecks.map((vr) => (
              <div key={vr.id} className="card p-5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-base font-semibold text-navy-900">{vr.label}</h3>
                    <div className="text-xs text-slate-500">
                      Preferred / Normalized value:{" "}
                      <strong className="text-navy-900">
                        {vr.consensus_value || "Not available"}
                      </strong>
                    </div>
                  </div>
                  <StatusBadge status={vr.status} />
                </div>
                <p className="text-sm text-slate-600">{vr.reason}</p>
                {vr.details_json?.observations && vr.details_json.observations.length > 0 && (
                  <div className="overflow-x-auto pt-1">
                    <table className="w-full text-xs border border-slate-200 rounded-lg overflow-hidden">
                      <thead className="bg-slate-50 text-slate-600">
                        <tr>
                          <th className="text-left px-3 py-2">Source</th>
                          <th className="text-left px-3 py-2">Reliability</th>
                          <th className="text-left px-3 py-2">Raw Value</th>
                          <th className="text-left px-3 py-2">Normalized</th>
                          <th className="text-left px-3 py-2">Variant</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {vr.details_json.observations.map((obs, idx) => (
                          <tr key={idx}>
                            <td className="px-3 py-2 font-medium text-navy-900">{obs.source_title}</td>
                            <td className="px-3 py-2 text-slate-600">{obs.reliability_category}</td>
                            <td className="px-3 py-2">{obs.raw_value}</td>
                            <td className="px-3 py-2 font-medium text-navy-900">{obs.normalized_value}</td>
                            <td className="px-3 py-2 text-slate-500">{obs.model_variant || "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <EvidencePanel items={vr.evidence} label="Inspect verbatim evidence" />
              </div>
            ))
          )}
        </div>
      )}

      {/* TAB: Conflicts */}
      {tab === "conflicts" && (
        <div className="space-y-4">
          {conflicts.length === 0 ? (
            <div className="card p-10 text-center space-y-2">
              <CheckCircle2 className="h-7 w-7 text-emerald-600 mx-auto" />
              <div className="text-sm font-medium text-navy-900">
                No conflicting specifications detected across matching variants.
              </div>
            </div>
          ) : (
            conflicts.map((vr) => (
              <div key={vr.id} className="card p-5 border-red-200 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-base font-semibold text-navy-900">{vr.label}</h3>
                  <StatusBadge status="CONFLICTING" />
                </div>
                <p className="text-sm text-slate-700">{vr.reason}</p>
                <EvidencePanel items={vr.evidence} label="View conflicting snippets" defaultOpen />
              </div>
            ))
          )}
        </div>
      )}

      {/* TAB: Missing */}
      {tab === "missing" && (
        <div className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
            Missing specifications represent fields required for the <strong>{data.category}</strong> category
            that were absent from all verified sources. They are reported honestly as{" "}
            <strong>Not available</strong> and are never treated as contradicted.
          </div>
          {missing.length === 0 ? (
            <div className="card p-10 text-center space-y-2">
              <CheckCircle2 className="h-7 w-7 text-emerald-600 mx-auto" />
              <div className="text-sm font-medium text-navy-900">
                All required fields are present (100% completeness).
              </div>
            </div>
          ) : (
            missing.map((m) => (
              <div key={m.id} className="card p-5 flex items-start justify-between gap-4">
                <div>
                  <h3 className="text-base font-semibold text-navy-900">{m.label}</h3>
                  <p className="text-sm text-slate-600 mt-1">{m.reason}</p>
                </div>
                <StatusBadge status="MISSING" />
              </div>
            ))
          )}
        </div>
      )}

      {/* TAB: Claims */}
      {tab === "claims" && (
        <div className="space-y-4">
          {data.claims.length === 0 ? (
            <div className="card p-10 text-center text-sm text-slate-500">
              No marketing, safety, performance, or certification claims were extracted.
            </div>
          ) : (
            data.claims.map((cl) => {
              const Icon =
                cl.status === "Supported"
                  ? CheckCircle2
                  : cl.status === "Contradicted"
                  ? XCircle
                  : HelpCircle;
              const iconCls =
                cl.status === "Supported"
                  ? "text-emerald-600"
                  : cl.status === "Contradicted"
                  ? "text-red-600"
                  : "text-amber-600";
              return (
                <div key={cl.id} className="card p-5 space-y-2.5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex items-start gap-2.5 min-w-0">
                      <Icon className={`h-5 w-5 mt-0.5 shrink-0 ${iconCls}`} />
                      <div>
                        <h3 className="text-sm font-semibold text-navy-900">
                          &ldquo;{cl.claim_text}&rdquo;
                        </h3>
                        <div className="text-xs text-slate-500 mt-0.5 capitalize">
                          {cl.claim_type} claim &middot; Source: {cl.source_title}
                        </div>
                      </div>
                    </div>
                    <StatusBadge status={cl.status} />
                  </div>
                  <p className="text-sm text-slate-700 pl-7">{cl.reason}</p>
                  <div className="pl-7 space-y-2">
                    <EvidencePanel items={[cl.evidence]} label="Claim source snippet" />
                    {cl.supporting_evidence.length > 0 && (
                      <EvidencePanel
                        items={cl.supporting_evidence}
                        label="Supporting authoritative evidence"
                        defaultOpen
                      />
                    )}
                    {cl.contradicting_evidence.length > 0 && (
                      <EvidencePanel
                        items={cl.contradicting_evidence}
                        label="Contradicting evidence"
                        defaultOpen
                      />
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>
      )}

      {/* TAB: v2 Panels */}
      {tab === "identity" && <IdentityPanel analysisId={data.id} />}
      {tab === "ledger" && <LedgerPanel productId={data.product_id} />}
      {tab === "conditions" && <ConditionsPanel analysisId={data.id} />}
      {tab === "network" && <NetworkPanel analysisId={data.id} />}
      {tab === "limitations" && <LimitationsAndCertsPanel analysisId={data.id} />}
      {tab === "complaints" && <ComplaintsPanel analysisId={data.id} />}
      {tab === "steps" && <StepsPanel analysisId={data.id} />}

      {/* TAB: Sources */}
      {tab === "sources" && (
        <div className="space-y-4">
          {data.sources.map((s) => (
            <div key={s.id} className="card p-5 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-semibold text-navy-900">{s.title}</h3>
                    {s.is_sample && <SampleBadge />}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5 uppercase">
                    {s.source_type} &middot; Fetch status:{" "}
                    <span
                      className={
                        s.fetch_status === "ok"
                          ? "text-emerald-700 font-semibold"
                          : "text-red-700 font-semibold"
                      }
                    >
                      {s.fetch_status}
                    </span>
                    {s.url ? ` · ${s.url}` : ""}
                  </div>
                </div>
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-navy-800">
                    {s.reliability_category}
                  </span>
                  <StatusBadge status={s.freshness_status} />
                </div>
              </div>

              {s.fetch_error ? (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">
                  Error: {s.fetch_error}
                </div>
              ) : (
                <div className="grid md:grid-cols-2 gap-4 text-xs">
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 space-y-1.5">
                    <div className="font-semibold text-navy-900">
                      Source Reliability (Rule-Based)
                    </div>
                    <p className="text-slate-600">{s.reliability_reason}</p>
                    {s.reliability_factors.length > 0 && (
                      <ul className="list-disc pl-4 text-slate-600 space-y-0.5">
                        {s.reliability_factors.map((f, i) => (
                          <li key={i}>{f}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 space-y-1.5">
                    <div className="font-semibold text-navy-900">Freshness Assessment</div>
                    <div>
                      Published date:{" "}
                      <strong className="text-navy-900">
                        {s.published_date || "Not available"}
                      </strong>
                      {s.freshness_age_days != null ? ` (${s.freshness_age_days} days old)` : ""}
                    </div>
                    <p className="text-slate-600">{s.freshness_reason}</p>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </AppShell>
  );
}
