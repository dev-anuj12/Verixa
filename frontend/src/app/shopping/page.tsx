"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  ImageOff,
  Layers,
  Loader2,
  Plus,
  Search,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Trash2,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, formatDate } from "@/lib/api";
import type {
  ShoppingListingItem,
  ShoppingSearchResponse,
  ShoppingSourceCoverage,
} from "@/lib/types_v3";

export default function SmartShoppingPage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [budgetInr, setBudgetInr] = useState("");
  const [brand, setBrand] = useState("");
  const [minRamGb, setMinRamGb] = useState("");
  const [usage, setUsage] = useState("");
  const [directUrls, setDirectUrls] = useState<string[]>([]);
  const [includeDemo, setIncludeDemo] = useState(false);

  const [sources, setSources] = useState<ShoppingSourceCoverage[]>([]);
  const [result, setResult] = useState<ShoppingSearchResponse | null>(null);
  const [searching, setSearching] = useState(false);
  const [verifyingId, setVerifyingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getShoppingSources()
      .then((res) => setSources(res.sources))
      .catch(() => {});
  }, []);

  const handleSearch = async (e?: React.FormEvent, overrideDemo?: boolean) => {
    if (e) e.preventDefault();
    const useQuery = query.trim() || "Best laptop under ₹60,000 for coding and college";
    if (!query.trim()) setQuery(useQuery);

    setSearching(true);
    setError(null);
    try {
      const res = await api.searchShopping({
        query: useQuery,
        category,
        budget_inr: budgetInr ? Number(budgetInr) : undefined,
        brand: brand.trim() || undefined,
        min_ram_gb: minRamGb ? Number(minRamGb) : undefined,
        intended_usage: usage.trim() || undefined,
        direct_urls: directUrls.map((u) => u.trim()).filter(Boolean),
        include_demo: overrideDemo !== undefined ? overrideDemo : includeDemo,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Smart Shopping search failed.");
    } finally {
      setSearching(false);
    }
  };

  const handleVerify = async (listingIds: number[], key: string) => {
    setVerifyingId(key);
    setError(null);
    try {
      const cat =
        category === "smartphone" || result?.parsed_requirements.category === "smartphone"
          ? "smartphone"
          : "laptop";
      const analysis = await api.verifyShoppingListing({
        listing_ids: listingIds,
        category: cat,
      });
      router.push(`/results/${analysis.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run verification on listing.");
      setVerifyingId(null);
    }
  };

  const recByListing = new Map(
    (result?.recommendations || []).map((r) => [r.listing_id, r])
  );
  const listingById = new Map<number, ShoppingListingItem>(
    (result?.listings || []).map((l) => [l.id, l])
  );

  return (
    <AppShell
      title="Smart Shopping"
      subtitle="Search Indian platforms, match exact SKUs & variants, and verify claims with VERIXA"
    >
      <div className="space-y-6">
        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 flex items-start gap-2">
            <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Search & Filters Card */}
        <form onSubmit={(e) => handleSearch(e)} className="card p-5 sm:p-6 space-y-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder='e.g. "Best laptop under ₹60,000 for coding and college" or exact model'
                className="input-field pl-10 py-2.5"
                aria-label="Product search query"
              />
            </div>
            <button type="submit" disabled={searching} className="btn-primary px-6 py-2.5 shrink-0">
              {searching ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Searching...
                </>
              ) : (
                <>
                  <ShoppingBag className="h-4 w-4" /> Search &amp; Match
                </>
              )}
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="input-field py-1.5 text-xs"
              >
                <option value="all">Auto / All</option>
                <option value="laptop">Laptop</option>
                <option value="smartphone">Smartphone</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Max Budget (₹)</label>
              <input
                type="number"
                min={1000}
                value={budgetInr}
                onChange={(e) => setBudgetInr(e.target.value)}
                placeholder="e.g. 60000"
                className="input-field py-1.5 text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Min RAM (GB)</label>
              <input
                type="number"
                min={2}
                value={minRamGb}
                onChange={(e) => setMinRamGb(e.target.value)}
                placeholder="e.g. 16"
                className="input-field py-1.5 text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Brand</label>
              <input
                type="text"
                value={brand}
                onChange={(e) => setBrand(e.target.value)}
                placeholder="Optional"
                className="input-field py-1.5 text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">Intended Usage</label>
              <input
                type="text"
                value={usage}
                onChange={(e) => setUsage(e.target.value)}
                placeholder="e.g. coding, college"
                className="input-field py-1.5 text-xs"
              />
            </div>
          </div>

          {/* Direct Product URLs */}
          <div className="border-t border-slate-100 pt-3 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-medium text-slate-700">
                Optional: Paste Indian Product URLs to fetch &amp; compare directly
              </span>
              <div className="flex items-center gap-3">
                <label className="inline-flex items-center gap-1.5 text-xs text-slate-600 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeDemo}
                    onChange={(e) => setIncludeDemo(e.target.checked)}
                    className="h-3.5 w-3.5 accent-accent-600"
                  />
                  <span>Include Judge Demo Catalog (DEMO DATA)</span>
                </label>
                <button
                  type="button"
                  onClick={() => setDirectUrls((u) => [...u, ""])}
                  className="text-xs font-medium text-accent-600 hover:underline inline-flex items-center gap-1"
                >
                  <Plus className="h-3.5 w-3.5" /> Add URL
                </button>
              </div>
            </div>
            {directUrls.map((u, idx) => (
              <div key={idx} className="flex gap-2">
                <input
                  type="url"
                  value={u}
                  onChange={(e) =>
                    setDirectUrls((prev) => prev.map((v, i) => (i === idx ? e.target.value : v)))
                  }
                  placeholder="https://www.amazon.in/... or manufacturer product page"
                  className="input-field py-1.5 text-xs flex-1"
                />
                <button
                  type="button"
                  onClick={() => setDirectUrls((prev) => prev.filter((_, i) => i !== idx))}
                  className="p-1.5 text-slate-400 hover:text-red-600"
                  aria-label="Remove URL"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        </form>

        {/* Source Availability & Search Coverage */}
        <div className="card p-4 space-y-2.5">
          <div className="text-xs font-semibold text-navy-900">
            Platform Availability &amp; Search Coverage
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
            {(result?.source_coverage || sources).map((cov) => (
              <div
                key={cov.platform}
                className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs space-y-1"
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="font-semibold text-navy-900 truncate">{cov.display_name}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                      cov.status === "searched" || cov.status === "ready"
                        ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                        : "bg-amber-50 text-amber-800 border border-amber-200"
                    }`}
                  >
                    {cov.status.replace(/_/g, " ")}
                  </span>
                </div>
                <p className="text-[11px] text-slate-500 leading-snug">{cov.message}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Results */}
        {!result ? (
          <div className="card p-10 text-center space-y-3">
            <ShoppingBag className="h-8 w-8 text-slate-400 mx-auto" />
            <h2 className="text-base font-semibold text-navy-900">
              Search by requirement, model, or paste product URLs
            </h2>
            <p className="text-xs text-slate-600 max-w-lg mx-auto">
              VERIXA only retrieves real listings from configured APIs or submitted URLs — never
              fabricated prices or scraped CAPTCHA-gated pages. Judges can also opt into the
              labelled <strong>DEMO DATA</strong> catalog.
            </p>
            <button
              type="button"
              onClick={() => {
                setIncludeDemo(true);
                handleSearch(undefined, true);
              }}
              className="btn-secondary text-xs"
            >
              <Sparkles className="h-3.5 w-3.5 text-accent-600" />
              Try Sample INR Search (DEMO DATA)
            </button>
          </div>
        ) : result.listings.length === 0 ? (
          <div className="card p-10 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-amber-600 mx-auto" />
            <h2 className="text-base font-semibold text-navy-900">
              No live listings retrieved from configured sources
            </h2>
            <p className="text-xs text-slate-600 max-w-lg mx-auto">
              Amazon India, Flipkart, Croma, and Reliance Digital search APIs require authorized
              credentials or direct product URLs. Paste public product URLs above, or enable{" "}
              <strong>Judge Demo Catalog (DEMO DATA)</strong> to test exact matching and ranking.
            </p>
          </div>
        ) : (
          <div className="space-y-6">
            {result.is_demo && (
              <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-medium text-amber-900">
                DEMO DATA: Showing explicitly opted-in sample Indian listings in INR for evaluation.
              </div>
            )}

            {/* Exact Product Match Groups */}
            <div className="card p-5 space-y-3">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <h2 className="text-base font-semibold text-navy-900 flex items-center gap-2">
                  <Layers className="h-4 w-4 text-accent-600" />
                  Exact Product Variant Groups ({result.matches.length})
                </h2>
                <span className="text-xs text-slate-500">
                  RAM, storage, colour, and region variants are separated automatically
                </span>
              </div>
              <div className="grid md:grid-cols-2 gap-3">
                {result.matches.map((mg) => {
                  const groupListings = mg.listing_ids
                    .map((lid) => listingById.get(lid))
                    .filter((x): x is ShoppingListingItem => Boolean(x));
                  const prices = groupListings
                    .map((g) => g.price_inr)
                    .filter((p): p is number => p != null);
                  return (
                    <div
                      key={mg.id}
                      className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-navy-900">
                          {mg.brand || "Brand Unspecified"} · {mg.model_number || mg.sku || "No SKU"}
                        </span>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                            mg.match_status === "EXACT_MATCH"
                              ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                              : "bg-amber-50 text-amber-800 border-amber-200"
                          }`}
                        >
                          {mg.match_status.replace(/_/g, " ")}
                        </span>
                      </div>
                      <div className="text-slate-600">
                        Variant: <strong>{mg.variant_label}</strong>
                        {prices.length > 0 && (
                          <span className="ml-3">
                            Price range:{" "}
                            <strong className="text-navy-900">
                              ₹{Math.min(...prices).toLocaleString("en-IN")}
                              {prices.length > 1 && Math.min(...prices) !== Math.max(...prices)
                                ? ` – ₹${Math.max(...prices).toLocaleString("en-IN")}`
                                : ""}
                            </strong>
                          </span>
                        )}
                      </div>
                      <p className="text-slate-600">{mg.reason}</p>
                      <div className="pt-1 flex justify-end">
                        <button
                          type="button"
                          disabled={verifyingId === `grp-${mg.id}`}
                          onClick={() => handleVerify(mg.listing_ids, `grp-${mg.id}`)}
                          className="btn-primary py-1.5 px-3 text-xs"
                        >
                          {verifyingId === `grp-${mg.id}` ? (
                            <>
                              <Loader2 className="h-3.5 w-3.5 animate-spin" /> Verifying...
                            </>
                          ) : (
                            <>
                              <ShieldCheck className="h-3.5 w-3.5" /> Verify Matched Group ({mg.listing_ids.length})
                            </>
                          )}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Ranked Listings + Transparent Recommendations */}
            <div className="space-y-4">
              <h2 className="text-base font-semibold text-navy-900">
                Ranked Listings &amp; Transparent Recommendations
              </h2>
              {result.recommendations.map((rec) => {
                const l = listingById.get(rec.listing_id);
                if (!l) return null;
                return (
                  <div key={l.id} className="card p-5 grid lg:grid-cols-12 gap-5 items-start">
                    {/* Image */}
                    <div className="lg:col-span-3 rounded-xl border border-slate-200 bg-slate-50 h-44 flex items-center justify-center overflow-hidden">
                      {l.image_url ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img
                          src={l.image_url}
                          alt={l.title}
                          referrerPolicy="no-referrer"
                          className="max-h-full w-full object-contain p-3"
                        />
                      ) : (
                        <div className="text-center px-3 text-slate-400 text-xs space-y-1">
                          <ImageOff className="h-6 w-6 mx-auto" />
                          <div>No product image</div>
                        </div>
                      )}
                    </div>

                    {/* Details */}
                    <div className="lg:col-span-5 space-y-2.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-full bg-navy-900 text-white px-2.5 py-0.5 text-xs font-bold">
                          Rank #{rec.rank}
                        </span>
                        <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                          {l.platform}
                        </span>
                        {l.is_demo && (
                          <span className="rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                            DEMO DATA
                          </span>
                        )}
                      </div>

                      <h3 className="text-base font-bold text-navy-900">{l.title}</h3>
                      <div className="text-xs text-slate-600 flex flex-wrap gap-x-4 gap-y-1">
                        <span>Brand: <strong>{l.brand || "Not available"}</strong></span>
                        <span>SKU/Model: <strong>{l.sku || l.model_number || "Not available"}</strong></span>
                        <span>RAM: <strong>{l.ram || "Not available"}</strong></span>
                        <span>Storage: <strong>{l.storage || "Not available"}</strong></span>
                      </div>

                      <div className="text-xl font-bold text-navy-900">
                        {l.price_inr != null
                          ? `₹${Number(l.price_inr).toLocaleString("en-IN")}`
                          : "Price Not available"}
                      </div>

                      <div className="text-[11px] text-slate-500 flex flex-wrap items-center gap-3">
                        <span>Seller: {l.seller || "Not specified"}</span>
                        <span>Fetched: {formatDate(l.fetched_at)}</span>
                        {l.product_url && (
                          <a
                            href={l.product_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-accent-600 hover:underline inline-flex items-center gap-1"
                          >
                            Listing URL <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>

                      <div className="pt-1">
                        <button
                          type="button"
                          disabled={verifyingId === `one-${l.id}`}
                          onClick={() => handleVerify([l.id], `one-${l.id}`)}
                          className="btn-primary py-2 px-4 text-xs"
                        >
                          {verifyingId === `one-${l.id}` ? (
                            <>
                              <Loader2 className="h-3.5 w-3.5 animate-spin" /> Running VERIXA...
                            </>
                          ) : (
                            <>
                              <ShieldCheck className="h-3.5 w-3.5" /> Verify with VERIXA
                            </>
                          )}
                        </button>
                      </div>
                    </div>

                    {/* Transparent Recommendation Reasoning */}
                    <div className="lg:col-span-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2.5 text-xs">
                      <div className="font-semibold text-navy-900 flex items-center justify-between">
                        <span>Transparent Match Breakdown</span>
                        <span className="font-mono text-[11px] text-slate-500">
                          {rec.score_breakdown.core_specs_present}/{rec.score_breakdown.core_specs_total} specs
                        </span>
                      </div>
                      <ul className="space-y-1 text-slate-700">
                        {rec.why_matches.map((w, i) => (
                          <li key={i} className="flex items-start gap-1.5">
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 mt-0.5 shrink-0" />
                            <span>{w}</span>
                          </li>
                        ))}
                      </ul>
                      {rec.unverified_notes.length > 0 && (
                        <div className="text-amber-800 bg-amber-50/80 border border-amber-200 rounded p-2 space-y-0.5">
                          <div className="font-semibold">Unverified / Missing:</div>
                          {rec.unverified_notes.map((u, i) => <div key={i}>• {u}</div>)}
                        </div>
                      )}
                      {rec.compromises.length > 0 && (
                        <div className="text-red-800 bg-red-50/80 border border-red-200 rounded p-2 space-y-0.5">
                          <div className="font-semibold">Compromises:</div>
                          {rec.compromises.map((c, i) => <div key={i}>• {c}</div>)}
                        </div>
                      )}
                      <div className="text-[11px] text-slate-500 pt-1 border-t border-slate-200">
                        {rec.score_breakdown.method}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
