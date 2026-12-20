"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, KeyRound, Loader2, RefreshCw, Save, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ModeBadge } from "@/components/StatusBadge";
import { api, formatDate } from "@/lib/api";
import type { SettingsResponse } from "@/lib/types";
import type { IntegrationProviderStatus } from "@/lib/types_v3";

const FLAG_LABELS: Record<string, string> = {
  FEATURE_IDENTITY: "Product Identity Checker",
  FEATURE_LEDGER: "Promise Ledger Snapshots & Diffs",
  FEATURE_CONDITIONS: "Hidden Purchase Conditions",
  FEATURE_NETWORK: "Claim Contradiction Network",
  FEATURE_LIMITATIONS: "Coverage & Limitations Panel",
  FEATURE_CERTS: "BIS / ISI / CRS Certification Checks",
  FEATURE_COMPLAINTS: "Customer Complaint Patterns",
  FEATURE_VAULT: "Evidence Vault",
  FEATURE_ORCHESTRATOR: "Orchestrator Step Logs",
  FEATURE_SHOPPING: "Smart Shopping (India)",
  FEATURE_INVOICE: "AI Invoice Upload",
  FEATURE_EXPLORE: "Global Explore & Comparison",
};

export default function SettingsPage() {
  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [days, setDays] = useState<number>(365);
  const [minReviews, setMinReviews] = useState<number>(5);
  const [flags, setFlags] = useState<Record<string, boolean>>({});
  const [providers, setProviders] = useState<IntegrationProviderStatus[]>([]);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [testNotice, setTestNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      api.getSettings(),
      api.getIntegrationsStatus().catch(() => ({ providers: [] as IntegrationProviderStatus[] })),
    ])
      .then(([s, intg]) => {
        setSettings(s);
        setDays(s.freshness_threshold_days);
        setMinReviews(s.min_review_count ?? 5);
        setFlags(s.feature_flags ?? {});
        setProviders(intg.providers ?? []);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load settings."))
      .finally(() => setLoading(false));
  }, []);

  const handleTestProvider = async (providerId: string) => {
    setTestingId(providerId);
    setTestNotice(null);
    setError(null);
    try {
      const res = await api.testIntegration(providerId);
      setProviders(res.providers);
      setTestNotice(`${res.result.provider_id}: ${res.result.message}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to test integration.");
    } finally {
      setTestingId(null);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      const updated = await api.updateSettings({
        freshness_threshold_days: Number(days),
        min_review_count: Number(minReviews),
        feature_flags: flags,
      });
      setSettings(updated);
      setDays(updated.freshness_threshold_days);
      setMinReviews(updated.min_review_count ?? 5);
      setFlags(updated.feature_flags ?? {});
      setSavedMsg("Settings saved. Re-run existing analyses to apply updated thresholds or feature flags.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell
      title="Settings"
      subtitle="Configure thresholds, v2 feature flags, and inspect runtime engine status"
    >
      {loading ? (
        <div className="card p-12 flex justify-center text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin mr-2 text-accent-600" /> Loading settings...
        </div>
      ) : (
        <div className="max-w-2xl space-y-6">
          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              {error}
            </div>
          )}
          {savedMsg && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{savedMsg}</span>
            </div>
          )}

          <form onSubmit={handleSave} className="card p-6 space-y-5">
            <h2 className="text-base font-semibold text-navy-900">Verification Thresholds</h2>
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">
                  Freshness Threshold (days)
                </label>
                <input
                  type="number"
                  min={1}
                  max={3650}
                  required
                  value={days}
                  onChange={(e) => setDays(Number(e.target.value))}
                  className="input-field"
                />
                <p className="text-[11px] text-slate-500 mt-1">
                  Undated sources are always &ldquo;Unknown date&rdquo;, never &ldquo;Outdated&rdquo;.
                </p>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">
                  Minimum Reviews for Complaint Patterns
                </label>
                <input
                  type="number"
                  min={1}
                  max={500}
                  required
                  value={minReviews}
                  onChange={(e) => setMinReviews(Number(e.target.value))}
                  className="input-field"
                />
                <p className="text-[11px] text-slate-500 mt-1">
                  Below this count, displays &ldquo;Insufficient data&rdquo;.
                </p>
              </div>
            </div>

            <div className="border-t border-slate-100 pt-4 space-y-3">
              <h3 className="text-sm font-semibold text-navy-900">Feature Flags</h3>
              <div className="grid sm:grid-cols-2 gap-2.5">
                {Object.keys(FLAG_LABELS).map((key) => (
                  <label
                    key={key}
                    className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs cursor-pointer"
                  >
                    <span className="font-medium text-navy-900">{FLAG_LABELS[key]}</span>
                    <input
                      type="checkbox"
                      checked={flags[key] !== false}
                      onChange={(e) => setFlags((prev) => ({ ...prev, [key]: e.target.checked }))}
                      className="h-4 w-4 accent-accent-600"
                    />
                  </label>
                ))}
              </div>
            </div>

            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Saving...
                </>
              ) : (
                <>
                  <Save className="h-4 w-4" /> Save Settings
                </>
              )}
            </button>
          </form>

          <div className="card p-6 space-y-3">
            <h2 className="text-base font-semibold text-navy-900">AI &amp; Extraction Engine</h2>
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-600">Active Mode</span>
              <ModeBadge mode={settings?.mode} />
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-600">Gemini API Key Configured</span>
              <span className="font-medium text-navy-900">
                {settings?.gemini_configured ? "Yes (backend env)" : "No (Local demo mode)"}
              </span>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-600">Configured Gemini Model</span>
              <code className="rounded bg-slate-100 px-2 py-0.5 text-xs text-navy-900">
                {settings?.gemini_model || "gemini-3.5-flash-lite"}
              </code>
            </div>
          </div>

          <div className="card p-6 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-navy-900 flex items-center gap-2">
                  <KeyRound className="h-4 w-4 text-accent-600" />
                  API Integrations
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Managed strictly via backend <code className="bg-slate-100 px-1 rounded">.env</code> or host secret manager. API keys are never exposed in the browser.
                </p>
              </div>
              <ShieldCheck className="h-5 w-5 text-emerald-600 shrink-0" />
            </div>

            {testNotice && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
                {testNotice}
              </div>
            )}

            <div className="space-y-3">
              {providers.map((p) => {
                const statusBadge =
                  p.connection_status === "connected"
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                    : p.connection_status === "configured_untested"
                      ? "bg-blue-50 text-blue-700 border-blue-200"
                      : p.connection_status === "rate_limited"
                        ? "bg-amber-50 text-amber-800 border-amber-200"
                        : p.connection_status === "auth_failed" || p.connection_status === "error" || p.connection_status === "timeout"
                          ? "bg-red-50 text-red-700 border-red-200"
                          : "bg-slate-100 text-slate-600 border-slate-200";
                return (
                  <div
                    key={p.provider_id}
                    className="rounded-xl border border-slate-200 p-4 space-y-2 bg-white"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="text-sm font-semibold text-navy-900">{p.provider_name}</div>
                        <div className="text-[11px] text-slate-500">{p.category}</div>
                      </div>
                      <div className="flex items-center gap-2">
                        <span
                          className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                            p.configured
                              ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                              : "border-slate-200 bg-slate-100 text-slate-600"
                          }`}
                        >
                          {p.configured ? "Configured" : "Not configured"}
                        </span>
                        <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${statusBadge}`}>
                          {p.connection_status.replace(/_/g, " ")}
                        </span>
                      </div>
                    </div>

                    <div className="grid sm:grid-cols-2 gap-2 text-xs text-slate-600 pt-1">
                      <div>
                        <span className="font-medium text-slate-700">Last successful connection:</span>{" "}
                        {p.last_successful_connection ? formatDate(p.last_successful_connection) : "Never"}
                      </div>
                      <div>
                        <span className="font-medium text-slate-700">Missing credentials:</span>{" "}
                        {p.missing_credentials.length > 0 ? (
                          <code className="bg-amber-50 text-amber-800 px-1.5 py-0.5 rounded text-[11px]">
                            {p.missing_credentials.join(", ")}
                          </code>
                        ) : (
                          "None"
                        )}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <p className="text-[11px] text-slate-500">{p.notes}</p>
                      {(p.provider_id === "gemini" || p.provider_id === "amazon_in" || p.provider_id === "flipkart") && (
                        <button
                          type="button"
                          onClick={() => handleTestProvider(p.provider_id)}
                          disabled={testingId === p.provider_id}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100 px-2.5 py-1 text-xs font-medium text-navy-900 disabled:opacity-50"
                        >
                          {testingId === p.provider_id ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <RefreshCw className="h-3.5 w-3.5" />
                          )}
                          Test Connection
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
