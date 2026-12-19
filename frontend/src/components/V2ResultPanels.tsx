"use client";

import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  History,
  Info,
  Loader2,
  MessageSquareWarning,
  ShieldCheck,
  Upload,
} from "lucide-react";
import { api, formatDate } from "@/lib/api";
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
} from "@/lib/types_v2";
import { ContradictionGraph } from "./ContradictionGraph";
import { EvidencePanel } from "./EvidencePanel";
import { StatusBadge } from "./StatusBadge";

function PanelLoading({ text }: { text: string }) {
  return (
    <div className="card p-10 flex items-center justify-center text-sm text-slate-500">
      <Loader2 className="h-4 w-4 animate-spin mr-2 text-accent-600" />
      {text}
    </div>
  );
}

function PanelError({ error }: { error: string }) {
  return (
    <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900 flex items-start gap-2">
      <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
      <span>{error}</span>
    </div>
  );
}

const V2_STATUS_CLASS: Record<string, string> = {
  EXACT_MATCH: "bg-emerald-50 text-emerald-700 border-emerald-200",
  POSSIBLE_MATCH: "bg-amber-50 text-amber-800 border-amber-200",
  VARIANT_MISMATCH: "bg-red-50 text-red-700 border-red-200",
  INSUFFICIENT_INFO: "bg-slate-100 text-slate-700 border-slate-300",
  VERIFIED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  NOT_FOUND: "bg-red-50 text-red-700 border-red-200",
  MISMATCH: "bg-red-50 text-red-700 border-red-200",
  EXPIRED: "bg-orange-50 text-orange-800 border-orange-200",
  UNABLE_TO_VERIFY: "bg-slate-100 text-slate-700 border-slate-300",
  NOT_STATED: "bg-slate-100 text-slate-600 border-slate-300",
  added: "bg-emerald-50 text-emerald-700 border-emerald-200",
  removed: "bg-red-50 text-red-700 border-red-200",
  changed: "bg-amber-50 text-amber-800 border-amber-200",
  VARIANT_DIFFERENCE: "bg-blue-50 text-blue-700 border-blue-200",
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  skipped: "bg-slate-100 text-slate-600 border-slate-300",
  failed: "bg-red-50 text-red-700 border-red-200",
};

function V2Pill({ status }: { status: string }) {
  const cls = V2_STATUS_CLASS[status] || "bg-slate-100 text-slate-700 border-slate-300";
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold whitespace-nowrap ${cls}`}>
      {status.replace(/_/g, " ")}
    </span>
  );
}

// 1. Identity Panel
export function IdentityPanel({ analysisId }: { analysisId: number }) {
  const [data, setData] = useState<IdentityResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getIdentity(analysisId).then(setData).catch((e) => setError(e.message));
  }, [analysisId]);

  if (error) return <PanelError error={error} />;
  if (!data) return <PanelLoading text="Checking product identity across sources..." />;

  return (
    <div className="space-y-4">
      <div className="card p-4 text-xs text-slate-600 space-y-1.5">
        <div className="font-semibold text-navy-900">
          Target Product: {data.product_name} ({data.target_brand || "Brand Not available"} · {data.target_model || "Model Not available"})
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-2 pt-1">
          {data.rule_table.map((r) => (
            <div key={r.status} className="rounded bg-slate-50 border border-slate-200 p-2">
              <V2Pill status={r.status} />
              <div className="text-[11px] text-slate-600 mt-1">{r.rule}</div>
            </div>
          ))}
        </div>
      </div>

      {data.checks.length === 0 ? (
        <div className="card p-8 text-center text-sm text-slate-500">No identity checks recorded.</div>
      ) : (
        data.checks.map((ch) => (
          <div key={ch.id} className={`card p-5 space-y-3 ${ch.excluded_from_conflicts ? "border-red-200" : ""}`}>
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold text-navy-900">{ch.source_title}</h3>
                <div className="text-xs text-slate-500">{ch.reliability_category} &middot; {ch.source_type.toUpperCase()}</div>
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                {ch.excluded_from_conflicts && (
                  <span className="rounded-full bg-red-100 border border-red-200 px-2.5 py-0.5 text-[11px] font-semibold text-red-800">
                    Excluded from conflicts
                  </span>
                )}
                <V2Pill status={ch.status} />
              </div>
            </div>
            <p className="text-xs text-slate-700">{ch.reason}</p>
            <div className="overflow-x-auto">
              <table className="w-full text-xs border border-slate-200 rounded-lg overflow-hidden">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="text-left px-3 py-1.5">Field</th>
                    <th className="text-left px-3 py-1.5">Target</th>
                    <th className="text-left px-3 py-1.5">Source</th>
                    <th className="text-left px-3 py-1.5">Outcome</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {ch.field_comparisons
                    .filter((fc) => fc.outcome !== "both_missing")
                    .map((fc) => (
                      <tr key={fc.field_key}>
                        <td className="px-3 py-1.5 font-medium capitalize text-navy-900">{fc.field_key.replace("_", " ")}</td>
                        <td className="px-3 py-1.5">{fc.target_value || "Not available"}</td>
                        <td className="px-3 py-1.5">{fc.source_value || "Not available"}</td>
                        <td className="px-3 py-1.5">
                          <span className={fc.outcome === "mismatch" ? "text-red-700 font-semibold" : fc.outcome === "match" ? "text-emerald-700 font-semibold" : "text-slate-500"}>
                            {fc.outcome.replace(/_/g, " ")}
                          </span>
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </div>
        ))
      )}
    </div>
  );
}

// 2. Promise Ledger Panel
export function LedgerPanel({ productId }: { productId: number }) {
  const [snaps, setSnaps] = useState<SnapshotItem[]>([]);
  const [fromId, setFromId] = useState<number | null>(null);
  const [toId, setToId] = useState<number | null>(null);
  const [diff, setDiff] = useState<SnapshotDiffResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getSnapshots(productId)
      .then((res) => {
        setSnaps(res.items);
        if (res.items.length >= 2) {
          setToId(res.items[0].id);
          setFromId(res.items[1].id);
        }
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [productId]);

  useEffect(() => {
    if (!fromId || !toId || fromId === toId) {
      setDiff(null);
      return;
    }
    api
      .getSnapshotDiff(productId, fromId, toId)
      .then(setDiff)
      .catch((e) => setError(e.message));
  }, [productId, fromId, toId]);

  if (error) return <PanelError error={error} />;
  if (loading) return <PanelLoading text="Loading immutable Promise Ledger snapshots..." />;

  return (
    <div className="space-y-5">
      <div className="card p-5 space-y-3">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <h3 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
            <History className="h-4 w-4 text-accent-600" />
            Immutable Snapshot Timeline ({snaps.length})
          </h3>
          {snaps.length >= 2 && (
            <div className="flex items-center gap-2 text-xs">
              <select
                value={fromId ?? ""}
                onChange={(e) => setFromId(Number(e.target.value))}
                className="input-field py-1 text-xs w-auto"
              >
                {snaps.map((s) => (
                  <option key={s.id} value={s.id}>
                    Snapshot #{s.snapshot_number} (From)
                  </option>
                ))}
              </select>
              <span>→</span>
              <select
                value={toId ?? ""}
                onChange={(e) => setToId(Number(e.target.value))}
                className="input-field py-1 text-xs w-auto"
              >
                {snaps.map((s) => (
                  <option key={s.id} value={s.id}>
                    Snapshot #{s.snapshot_number} (To)
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        <div className="divide-y divide-slate-100">
          {snaps.map((s) => (
            <div key={s.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
              <div>
                <span className="font-semibold text-navy-900">Snapshot #{s.snapshot_number}</span>
                <span className="text-slate-500 ml-2">{formatDate(s.created_at)}</span>
                <span className="text-slate-400 ml-2 font-mono">
                  sha256: {s.listing_text_hash.slice(0, 12)}…
                </span>
              </div>
              <div className="text-slate-600">
                {s.specs_count} specs &middot; {s.claims_count} claims &middot; Identity: <strong>{s.identity_fingerprint || "UNKNOWN"}</strong>
              </div>
            </div>
          ))}
        </div>
      </div>

      {snaps.length < 2 ? (
        <div className="card p-8 text-center text-sm text-slate-500">
          Only 1 snapshot exists so far. Re-scan or add an updated listing for this product to view side-by-side diffs.
        </div>
      ) : diff ? (
        <div className="card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-navy-900">
              Diff: Snapshot #{diff.from_snapshot.snapshot_number} → #{diff.to_snapshot.snapshot_number}
            </h3>
            <span className="text-xs text-slate-500">{diff.change_count} change(s)</span>
          </div>
          {diff.changes.length === 0 ? (
            <div className="text-sm text-emerald-700 flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4" />
              No changes detected between these snapshots.
            </div>
          ) : (
            <div className="space-y-2.5">
              {diff.changes.map((ch, idx) => (
                <div key={idx} className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-navy-900">{ch.label} ({ch.section})</span>
                    <V2Pill status={ch.change_type} />
                  </div>
                  <div className="grid sm:grid-cols-2 gap-3">
                    <div className="rounded bg-white border border-slate-200 p-2">
                      <div className="text-[10px] font-semibold text-slate-400 uppercase">Previous</div>
                      <div className="font-medium text-navy-900 mt-0.5">{ch.old_value || "Not present"}</div>
                      {ch.old_evidence && (
                        <div className="font-mono text-[11px] text-slate-500 mt-1">&ldquo;{ch.old_evidence}&rdquo;</div>
                      )}
                    </div>
                    <div className="rounded bg-white border border-slate-200 p-2">
                      <div className="text-[10px] font-semibold text-slate-400 uppercase">Updated</div>
                      <div className="font-medium text-navy-900 mt-0.5">{ch.new_value || "Removed"}</div>
                      {ch.new_evidence && (
                        <div className="font-mono text-[11px] text-slate-500 mt-1">&ldquo;{ch.new_evidence}&rdquo;</div>
                      )}
                    </div>
                  </div>
                  {ch.note && <div className="text-slate-600">{ch.note}</div>}
                </div>
              ))}
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}

// 3. Hidden Purchase Conditions Panel
export function ConditionsPanel({ analysisId }: { analysisId: number }) {
  const [data, setData] = useState<ConditionsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getConditions(analysisId).then(setData).catch((e) => setError(e.message));
  }, [analysisId]);

  if (error) return <PanelError error={error} />;
  if (!data) return <PanelLoading text="Scanning sources for hidden purchase conditions..." />;

  return (
    <div className="space-y-3">
      <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-600">
        Detected clauses are presented neutrally as <strong>conditions to be aware of</strong> — never labeled &ldquo;unfair&rdquo;. Every quote is substring-verified against stored source text.
      </div>
      {data.conditions.length === 0 ? (
        <div className="card p-8 text-center text-sm text-slate-500">
          No warranty exclusions, restocking fees, or return restrictions were detected in the submitted sources.
        </div>
      ) : (
        data.conditions.map((c) => (
          <div key={c.id} className="card p-5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold uppercase tracking-wide text-accent-700">
                {c.category_label}
              </span>
              <span className="text-xs text-slate-500">
                {c.source_title} &middot; {c.location || "Body"}
              </span>
            </div>
            <p className="text-sm text-navy-900">{c.plain_explanation}</p>
            <blockquote className="border-l-2 border-amber-500 bg-amber-50/50 pl-3 py-2 pr-2 font-mono text-xs text-navy-900 rounded">
              &ldquo;{c.clause_text}&rdquo;
            </blockquote>
          </div>
        ))
      )}
    </div>
  );
}

// 4. Network Panel wrapper
export function NetworkPanel({ analysisId }: { analysisId: number }) {
  const [data, setData] = useState<NetworkResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getNetwork(analysisId).then(setData).catch((e) => setError(e.message));
  }, [analysisId]);

  if (error) return <PanelError error={error} />;
  if (!data) return <PanelLoading text="Building claim contradiction network..." />;
  return <ContradictionGraph network={data} />;
}

// 5. Limitations & Certifications Panel
export function LimitationsAndCertsPanel({ analysisId }: { analysisId: number }) {
  const [lim, setLim] = useState<LimitationsResponse | null>(null);
  const [certs, setCerts] = useState<CertificationsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeCertId, setActiveCertId] = useState<number | null>(null);
  const [manualForm, setManualForm] = useState({ cert_number: "", manufacturer: "", brand: "", model: "", expiry_date: "", raw_record_text: "" });
  const [submitting, setSubmitting] = useState(false);

  const load = () => {
    Promise.all([api.getLimitations(analysisId), api.getCertifications(analysisId)])
      .then(([l, c]) => {
        setLim(l);
        setCerts(c);
      })
      .catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, [analysisId]);

  const submitManual = async (certId: number) => {
    setSubmitting(true);
    setError(null);
    try {
      await api.submitManualCert(certId, {
        cert_number: manualForm.cert_number || undefined,
        manufacturer: manualForm.manufacturer || undefined,
        brand: manualForm.brand || undefined,
        model: manualForm.model || undefined,
        expiry_date: manualForm.expiry_date || undefined,
        raw_record_text: manualForm.raw_record_text || undefined,
      });
      setActiveCertId(null);
      setManualForm({ cert_number: "", manufacturer: "", brand: "", model: "", expiry_date: "", raw_record_text: "" });
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to verify manual record.");
    } finally {
      setSubmitting(false);
    }
  };

  if (error) return <PanelError error={error} />;
  if (!lim || !certs) return <PanelLoading text="Loading limitations and certification checks..." />;

  return (
    <div className="space-y-6">
      {/* Evidence Coverage vs Claim Truth */}
      <div className="card p-5 space-y-4">
        <div>
          <h3 className="text-base font-semibold text-navy-900 flex items-center gap-2">
            <Info className="h-4 w-4 text-accent-600" />
            Evidence Coverage &amp; Limitations
          </h3>
          <p className="text-xs text-slate-600 mt-1">{lim.separation_note}</p>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 text-xs">
          {[
            ["Submitted", lim.counts.sources_submitted],
            ["Fetched OK", lim.counts.sources_fetched_ok],
            ["Failed/Blocked", lim.counts.sources_failed_or_blocked],
            ["Undated", lim.counts.sources_undated],
            ["Outdated", lim.counts.sources_outdated],
            ["Fields Covered", `${lim.counts.fields_covered}/${lim.counts.fields_applicable}`],
          ].map(([k, v]) => (
            <div key={String(k)} className="rounded-lg bg-slate-50 border border-slate-200 p-2.5">
              <div className="text-slate-500 text-[11px]">{k}</div>
              <div className="text-lg font-bold text-navy-900">{v}</div>
            </div>
          ))}
        </div>

        {lim.limitations.length > 0 && (
          <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-5">
            {lim.limitations.map((txt, i) => (
              <li key={i}>{txt}</li>
            ))}
          </ul>
        )}
      </div>

      {/* Certifications (BIS CRS / ISI / IS) */}
      <div className="card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-semibold text-navy-900 flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-accent-600" />
              Certification Verification (BIS / ISI / CRS)
            </h3>
            <p className="text-xs text-slate-600 mt-0.5">{certs.note}</p>
          </div>
          {certs.items.length === 0 && <V2Pill status="NOT_STATED" />}
        </div>

        {certs.items.length === 0 ? (
          <div className="text-xs text-slate-500">
            No BIS CRS/ISI/IS numbers were found in the submitted sources.
          </div>
        ) : (
          <div className="space-y-3">
            {certs.items.map((c) => (
              <div key={c.id} className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-bold text-navy-900 text-sm">{c.cert_number || "Not stated"}</span>
                    <span className="text-slate-500 ml-2">{c.scheme} &middot; {c.source_title}</span>
                  </div>
                  <V2Pill status={c.status} />
                </div>
                <p className="text-slate-700">{c.reason}</p>
                {c.mismatches.length > 0 && (
                  <ul className="list-disc pl-5 text-red-700">
                    {c.mismatches.map((m, i) => <li key={i}>{m}</li>)}
                  </ul>
                )}
                <div className="flex flex-wrap items-center gap-3">
                  {c.official_portal_url && (
                    <a
                      href={c.official_portal_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-accent-600 font-medium hover:underline"
                    >
                      Open {c.official_source_name || "Official Portal"} <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() => setActiveCertId(activeCertId === c.id ? null : c.id)}
                    className="btn-secondary py-1 px-2.5 text-xs"
                  >
                    Paste / Match Official Record
                  </button>
                </div>

                {activeCertId === c.id && (
                  <div className="rounded-lg border border-slate-200 bg-white p-3 space-y-2.5 mt-2">
                    <div className="grid sm:grid-cols-2 gap-2">
                      <input
                        placeholder="Certificate No (e.g. R-41098234)"
                        value={manualForm.cert_number}
                        onChange={(e) => setManualForm({ ...manualForm, cert_number: e.target.value })}
                        className="input-field py-1.5 text-xs"
                      />
                      <input
                        placeholder="Manufacturer Name"
                        value={manualForm.manufacturer}
                        onChange={(e) => setManualForm({ ...manualForm, manufacturer: e.target.value })}
                        className="input-field py-1.5 text-xs"
                      />
                      <input
                        placeholder="Brand Name"
                        value={manualForm.brand}
                        onChange={(e) => setManualForm({ ...manualForm, brand: e.target.value })}
                        className="input-field py-1.5 text-xs"
                      />
                      <input
                        placeholder="Model Number"
                        value={manualForm.model}
                        onChange={(e) => setManualForm({ ...manualForm, model: e.target.value })}
                        className="input-field py-1.5 text-xs"
                      />
                      <input
                        type="date"
                        value={manualForm.expiry_date}
                        onChange={(e) => setManualForm({ ...manualForm, expiry_date: e.target.value })}
                        className="input-field py-1.5 text-xs"
                        title="Optional explicit expiry date from official record"
                      />
                    </div>
                    <textarea
                      rows={2}
                      placeholder="Or paste key: value text from BIS portal..."
                      value={manualForm.raw_record_text}
                      onChange={(e) => setManualForm({ ...manualForm, raw_record_text: e.target.value })}
                      className="input-field text-xs font-mono"
                    />
                    <button
                      type="button"
                      disabled={submitting}
                      onClick={() => submitManual(c.id)}
                      className="btn-primary py-1.5 text-xs"
                    >
                      {submitting ? "Verifying..." : "Verify Against Listing"}
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// 6. Complaint Patterns Panel
export function ComplaintsPanel({ analysisId }: { analysisId: number }) {
  const [data, setData] = useState<ComplaintsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  const load = () => {
    api.getComplaints(analysisId).then(setData).catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, [analysisId]);

  const onUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const updated = await api.uploadReviews(analysisId, file, file.name);
      setData(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload reviews.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  return (
    <div className="space-y-4">
      <div className="card p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs text-slate-600">
          Upload customer reviews (CSV, TXT, or JSON). Opinions are always labelled{" "}
          <strong>customer-reported</strong>, never verified fact.
        </div>
        <label className="btn-secondary py-1.5 px-3 text-xs cursor-pointer">
          <Upload className="h-3.5 w-3.5" />
          {uploading ? "Uploading..." : "Upload Reviews"}
          <input type="file" accept=".csv,.txt,.json" onChange={onUpload} className="hidden" />
        </label>
      </div>

      {error && <PanelError error={error} />}
      {!data ? (
        <PanelLoading text="Loading customer-reported complaint patterns..." />
      ) : data.insufficient_data ? (
        <div className="card p-8 text-center space-y-2">
          <MessageSquareWarning className="h-7 w-7 text-amber-600 mx-auto" />
          <div className="text-sm font-semibold text-navy-900">Insufficient data</div>
          <p className="text-xs text-slate-600 max-w-md mx-auto">{data.message}</p>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="card p-4 text-xs text-slate-600 flex flex-wrap justify-between gap-2">
            <span>
              <strong>{data.total_reviews}</strong> customer-reported review(s)
              {data.date_range ? ` · ${data.date_range.min} to ${data.date_range.max}` : ""}
            </span>
            <span className="rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[11px] font-medium text-amber-800">
              customer-reported
            </span>
          </div>

          {data.claim_comparisons.length > 0 && (
            <div className="card p-5 space-y-2.5">
              <h4 className="text-sm font-semibold text-navy-900">Comparison with Seller Claims</h4>
              {data.claim_comparisons.map((cc, i) => (
                <div key={i} className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-navy-900">&ldquo;{cc.claim_text}&rdquo;</span>
                    <StatusBadge status={cc.claim_status} />
                  </div>
                  <p className="text-slate-600">{cc.note}</p>
                </div>
              ))}
            </div>
          )}

          <div className="grid md:grid-cols-2 gap-4">
            {data.category_counts.map((cat) => (
              <div key={cat.category} className="card p-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-semibold capitalize text-navy-900">{cat.category}</h4>
                  <span className="rounded-full bg-navy-900 text-white px-2.5 py-0.5 text-xs font-semibold">
                    {cat.count} mention(s)
                  </span>
                </div>
                <div className="space-y-1.5">
                  {cat.excerpts.map((ex) => (
                    <div key={ex.review_ref} className="rounded bg-slate-50 border border-slate-200 p-2 text-xs text-slate-700">
                      <div className="text-[10px] text-slate-400 mb-0.5">
                        {ex.review_ref} &middot; {ex.review_date || "Undated"} &middot; customer-reported
                      </div>
                      &ldquo;{ex.excerpt}&rdquo;
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// 7. Orchestrator Analysis Steps Panel
export function StepsPanel({ analysisId }: { analysisId: number }) {
  const [steps, setSteps] = useState<AnalysisStepItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSteps(analysisId)
      .then((res) => setSteps(res.steps))
      .catch((e) => setError(e.message));
  }, [analysisId]);

  if (error) return <PanelError error={error} />;
  if (!steps) return <PanelLoading text="Loading orchestrator step logs..." />;

  return (
    <div className="card overflow-hidden">
      <div className="px-5 py-3.5 border-b border-slate-200 text-xs text-slate-600">
        Orchestrator task-graph log showing service groups, durations, status, and linked provenance Evidence IDs.
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead className="bg-slate-50 text-left text-slate-600 border-b border-slate-200">
            <tr>
              <th className="px-4 py-2.5">Step</th>
              <th className="px-4 py-2.5">Service Group</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5">Duration</th>
              <th className="px-4 py-2.5">Provenance IDs</th>
              <th className="px-4 py-2.5">Outputs / Error</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {steps.map((s) => (
              <tr key={s.id}>
                <td className="px-4 py-2.5 font-mono font-medium text-navy-900">{s.step_name}</td>
                <td className="px-4 py-2.5 text-slate-600">{s.service_group}</td>
                <td className="px-4 py-2.5"><V2Pill status={s.status} /></td>
                <td className="px-4 py-2.5 text-slate-600">{s.duration_ms} ms</td>
                <td className="px-4 py-2.5 font-mono text-[11px] text-slate-500">
                  {s.provenance_evidence_ids.length > 0
                    ? `${s.provenance_evidence_ids.length} item(s) [${s.provenance_evidence_ids.slice(0, 5).join(", ")}${s.provenance_evidence_ids.length > 5 ? "…" : ""}]`
                    : "—"}
                </td>
                <td className="px-4 py-2.5 text-slate-600">
                  {s.error_message ? (
                    <span className="text-red-700">{s.error_message}</span>
                  ) : (
                    <span className="font-mono text-[11px]">{JSON.stringify(s.outputs_summary)}</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
