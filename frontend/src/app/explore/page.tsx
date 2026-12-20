"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  CheckCircle2,
  Compass,
  ExternalLink,
  GitCompareArrows,
  Loader2,
  Package,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Star,
  X,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, formatDate } from "@/lib/api";
import type {
  ExploreCompareResponse,
  ExploreListing,
  ExploreProductDetail,
  ExploreSearchResponse,
  ShoppingSourceCoverage,
} from "@/lib/types_v3";

const CATEGORIES = [
  { id: "all", label: "All Products" },
  { id: "smartphone", label: "Smartphones" },
  { id: "laptop", label: "Laptops" },
  { id: "tablet", label: "Tablets" },
  { id: "headphones", label: "Headphones" },
  { id: "electronics", label: "Electronics" },
  { id: "appliances", label: "Home Appliances" },
  { id: "accessories", label: "Accessories" },
];

const EXAMPLE_SEARCHES = [
  "HP Pavilion 14",
  "iPhone 16",
  "Samsung Galaxy S25",
  "Sony WH-1000XM5",
  "Lenovo IdeaPad Slim 5",
];

function formatInr(val?: number | null): string {
  if (val == null) return "Price unavailable";
  return `₹${Math.round(val).toLocaleString("en-IN")}`;
}

export default function ExplorePage() {
  const router = useRouter();

  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [brand, setBrand] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [retailer, setRetailer] = useState("all");
  const [availability, setAvailability] = useState("all");
  const [sort, setSort] = useState("relevance");
  const [directUrlsText, setDirectUrlsText] = useState("");
  const [includeDemo, setIncludeDemo] = useState(false);

  const [sources, setSources] = useState<ShoppingSourceCoverage[]>([]);
  const [result, setResult] = useState<ExploreSearchResponse | null>(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [compareData, setCompareData] = useState<ExploreCompareResponse | null>(null);
  const [comparing, setComparing] = useState(false);

  const [detailData, setDetailData] = useState<ExploreProductDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [verifyingId, setVerifyingId] = useState<number | null>(null);

  useEffect(() => {
    api
      .exploreSources()
      .then((res) => setSources(res.sources || []))
      .catch(() => {});
    if (typeof window !== "undefined") {
      const sp = new URLSearchParams(window.location.search);
      const qParam = sp.get("q");
      if (qParam && qParam.trim()) {
        setQuery(qParam.trim());
        runSearch(qParam.trim());
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runSearch = async (
    overrideQuery?: string,
    overrideSort?: string,
    overrideDemo?: boolean
  ) => {
    const urls = directUrlsText
      .split(/\r?\n|,/)
      .map((s) => s.trim())
      .filter(Boolean);

    if (urls.length > 6) {
      setError("Please submit at most 6 product URLs per search.");
      return;
    }
    for (const u of urls) {
      if (!/^https?:\/\/[^\s]+$/i.test(u)) {
        setError(`Invalid URL "${u}". Only http:// and https:// product URLs are allowed.`);
        return;
      }
    }

    const q = (overrideQuery ?? query).trim() || (urls.length > 0 ? "Direct Product URL Lookup" : "");
    if (!q) {
      setError("Enter a product name, brand, model number, or paste direct product URLs.");
      return;
    }
    setSearching(true);
    setError(null);
    setCompareData(null);
    try {
      const data = await api.exploreSearch({
        q,
        category,
        brand: brand.trim() || undefined,
        min_price: minPrice ? Number(minPrice) : undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        retailer: retailer !== "all" ? retailer : undefined,
        availability: availability !== "all" ? availability : undefined,
        sort: overrideSort ?? sort,
        direct_urls: urls,
        include_demo: overrideDemo ?? includeDemo,
      });
      setResult(data);
      setSelectedIds([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Explore search failed.");
    } finally {
      setSearching(false);
    }
  };

  const handleLoadJudgeDemo = () => {
    setIncludeDemo(true);
    setCategory("laptop");
    setQuery("AeroTech");
    runSearch("AeroTech", sort, true);
  };

  const toggleCompareId = (id: number) => {
    setSelectedIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 4) return prev;
      return [...prev, id];
    });
  };

  const handleCompareSelected = async () => {
    if (selectedIds.length < 2) return;
    setComparing(true);
    setError(null);
    try {
      const cmp = await api.exploreCompare(selectedIds);
      setCompareData(cmp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed.");
    } finally {
      setComparing(false);
    }
  };

  const handleViewProduct = async (listingId: number) => {
    setDetailLoading(true);
    setDetailData(null);
    try {
      const d = await api.exploreProduct(listingId);
      setDetailData(d);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load product details.");
    } finally {
      setDetailLoading(false);
    }
  };

  const handleVerifyWithVerixa = async (listing: ExploreListing) => {
    setVerifyingId(listing.id);
    setError(null);
    try {
      const cat =
        category === "smartphone" || category === "laptop" ? category : "laptop";
      const analysis = await api.exploreVerify({
        listing_ids: [listing.id],
        category: cat,
      });
      router.push(`/results/${analysis.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed.");
      setVerifyingId(null);
    }
  };

  return (
    <AppShell
      title="Explore Products. Compare Smarter. Buy Confidently."
      subtitle="Discover products across shopping platforms, compare specifications and prices, and verify product information before purchasing."
    >
      <div className="space-y-6">
        {/* Search & Filters Card */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            runSearch();
          }}
          className="card p-5 space-y-4"
        >
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search mobile phones, laptops, appliances, brands or model numbers..."
                className="input-field pl-10 py-2.5 text-sm"
              />
            </div>
            <button type="submit" disabled={searching} className="btn-primary px-6">
              {searching ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Searching...
                </>
              ) : (
                <>
                  <Compass className="h-4 w-4" /> Explore Products
                </>
              )}
            </button>
          </div>

          {/* Example Searches */}
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="text-slate-500 font-medium">Examples:</span>
            {EXAMPLE_SEARCHES.map((ex) => (
              <button
                key={ex}
                type="button"
                onClick={() => {
                  setQuery(ex);
                  runSearch(ex);
                }}
                className="rounded-full border border-slate-200 bg-slate-50 hover:bg-slate-100 px-3 py-1 text-slate-700 transition"
              >
                {ex}
              </button>
            ))}
          </div>

          {/* Category Pills */}
          <div className="flex flex-wrap gap-2 pt-1">
            {CATEGORIES.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setCategory(c.id)}
                className={`rounded-lg px-3 py-1.5 text-xs font-medium transition border ${
                  category === c.id
                    ? "bg-navy-900 text-white border-navy-900"
                    : "bg-white text-slate-600 border-slate-200 hover:border-slate-300"
                }`}
              >
                {c.label}
              </button>
            ))}
          </div>

          {/* Filter & Sort Controls */}
          <div className="grid sm:grid-cols-2 lg:grid-cols-6 gap-3 pt-2 border-t border-slate-100">
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">Brand</label>
              <input
                type="text"
                value={brand}
                onChange={(e) => setBrand(e.target.value)}
                placeholder="Any brand"
                className="input-field text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">Min Price (₹)</label>
              <input
                type="number"
                min={0}
                value={minPrice}
                onChange={(e) => setMinPrice(e.target.value)}
                placeholder="0"
                className="input-field text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">Max Price (₹)</label>
              <input
                type="number"
                min={0}
                value={maxPrice}
                onChange={(e) => setMaxPrice(e.target.value)}
                placeholder="Any"
                className="input-field text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">Retailer</label>
              <select
                value={retailer}
                onChange={(e) => setRetailer(e.target.value)}
                className="input-field text-xs"
              >
                <option value="all">All Retailers</option>
                <option value="Amazon">Amazon India</option>
                <option value="Flipkart">Flipkart</option>
                <option value="Croma">Croma</option>
                <option value="Reliance">Reliance Digital</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">Availability</label>
              <select
                value={availability}
                onChange={(e) => setAvailability(e.target.value)}
                className="input-field text-xs"
              >
                <option value="all">All</option>
                <option value="in_stock">In Stock / Listed</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">Sort By</label>
              <select
                value={sort}
                onChange={(e) => {
                  const next = e.target.value;
                  setSort(next);
                  if (result) runSearch(undefined, next);
                }}
                className="input-field text-xs"
              >
                <option value="relevance">Most relevant</option>
                <option value="price_asc">Price: Low to High</option>
                <option value="price_desc">Price: High to Low</option>
                <option value="rating_desc">Highest rating</option>
              </select>
            </div>
          </div>

          {/* Direct Product URLs + Opt-in Demo Toggle */}
          <div className="grid md:grid-cols-3 gap-3 pt-3 border-t border-slate-100 items-start">
            <div className="md:col-span-2 space-y-1">
              <label className="block text-xs font-semibold text-navy-900">
                Direct Product or Official Manufacturer URLs
              </label>
              <p className="text-[11px] text-slate-500">
                Paste 1–6 public URLs (one per line) from hp.com, lenovo.com, apple.com, samsung.com, croma.com, etc.
              </p>
              <textarea
                rows={2}
                value={directUrlsText}
                onChange={(e) => setDirectUrlsText(e.target.value)}
                placeholder="https://www.hp.com/in-en/shop/... or official manufacturer product page URL"
                className="input-field text-xs"
              />
            </div>
            <div className="space-y-2">
              <label className="flex items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-xs cursor-pointer">
                <div>
                  <div className="font-semibold text-amber-900">Include Sample Catalog (DEMO DATA)</div>
                  <div className="text-[11px] text-amber-700">AeroTech Aero 14 &amp; Zenith Pro 15</div>
                </div>
                <input
                  type="checkbox"
                  checked={includeDemo}
                  onChange={(e) => setIncludeDemo(e.target.checked)}
                  className="h-4 w-4 accent-amber-600"
                />
              </label>
              <button
                type="button"
                onClick={handleLoadJudgeDemo}
                disabled={searching}
                className="w-full rounded-xl border border-amber-300 bg-amber-100 hover:bg-amber-200/80 px-3 py-2 text-xs font-semibold text-amber-950 transition"
              >
                Load Judge Demo Dataset
              </button>
            </div>
          </div>
        </form>

        {/* Source Coverage */}
        {(result?.coverage || sources).length > 0 && (
          <div className="card p-4">
            <div className="flex items-center gap-2 text-xs font-semibold text-navy-900 mb-2.5">
              <SlidersHorizontal className="h-3.5 w-3.5 text-accent-600" />
              Platform Coverage &amp; Source Availability
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
              {(result?.coverage || sources).map((cov) => (
                <div
                  key={cov.platform}
                  className="rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2 flex items-start justify-between gap-2"
                >
                  <div>
                    <div className="font-semibold text-navy-900">{cov.display_name}</div>
                    <div className="text-[11px] text-slate-600 mt-0.5">{cov.message}</div>
                  </div>
                  <span
                    className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-medium border ${
                      cov.status === "searched" || cov.status === "ready"
                        ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                        : cov.status === "demo_only"
                          ? "bg-amber-50 text-amber-800 border-amber-200"
                          : "bg-slate-100 text-slate-600 border-slate-200"
                    }`}
                  >
                    {cov.status.replace(/_/g, " ")}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            {error}
          </div>
        )}

        {/* Sticky Compare Bar */}
        {selectedIds.length > 0 && (
          <div className="card p-3.5 border-accent-200 bg-accent-50/50 flex flex-wrap items-center justify-between gap-3">
            <div className="text-xs font-medium text-navy-900">
              <span className="font-semibold">{selectedIds.length}</span> product(s) selected for comparison (select 2–4)
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setSelectedIds([]);
                  setCompareData(null);
                }}
                className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Clear
              </button>
              <button
                type="button"
                disabled={selectedIds.length < 2 || comparing}
                onClick={handleCompareSelected}
                className="btn-primary text-xs py-1.5 px-4 disabled:opacity-50"
              >
                {comparing ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" /> Comparing...
                  </>
                ) : (
                  <>
                    <GitCompareArrows className="h-3.5 w-3.5" /> Compare Selected ({selectedIds.length})
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* Comparison Table View */}
        {compareData && (
          <div className="card p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-navy-900 flex items-center gap-2">
                <GitCompareArrows className="h-4 w-4 text-accent-600" />
                Side-by-Side Product Comparison
              </h2>
              <button
                type="button"
                onClick={() => setCompareData(null)}
                className="text-xs text-slate-500 hover:text-navy-900 flex items-center gap-1"
              >
                <X className="h-3.5 w-3.5" /> Close
              </button>
            </div>

            {compareData.variant_warning && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 flex items-start gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
                <span>{compareData.variant_warning}</span>
              </div>
            )}

            <div className="grid sm:grid-cols-3 gap-3 text-xs">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-slate-500">Lowest Listed Price</div>
                <div className="text-base font-bold text-navy-900 mt-0.5">
                  {formatInr(compareData.pricing.lowest_price_inr)}
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-slate-500">Highest Listed Price</div>
                <div className="text-base font-bold text-navy-900 mt-0.5">
                  {formatInr(compareData.pricing.highest_price_inr)}
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-slate-500">Price Spread</div>
                <div className="text-base font-bold text-navy-900 mt-0.5">
                  {compareData.pricing.price_spread_inr != null
                    ? formatInr(compareData.pricing.price_spread_inr)
                    : "Not available"}
                </div>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 text-left">
                    <th className="py-2 pr-4 font-semibold text-slate-600">Parameter</th>
                    {compareData.items.map((it) => (
                      <th key={it.id} className="py-2 px-3 font-semibold text-navy-900 min-w-[180px]">
                        <div>{it.title}</div>
                        <div className="text-[11px] font-normal text-slate-500">
                          {it.platform} • {formatInr(it.price_inr)}
                        </div>
                      </th>
                    ))}
                    <th className="py-2 pl-3 font-semibold text-slate-600">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {compareData.spec_rows.map((row) => (
                    <tr key={row.field_key}>
                      <td className="py-2.5 pr-4 font-medium text-slate-700">{row.label}</td>
                      {compareData.items.map((it) => (
                        <td key={it.id} className="py-2.5 px-3 text-slate-700">
                          {row.values[String(it.id)] || "Not available"}
                        </td>
                      ))}
                      <td className="py-2.5 pl-3">
                        <span
                          className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-medium border ${
                            row.status === "CONSISTENT"
                              ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                              : row.status === "CONFLICTING"
                                ? "bg-red-50 text-red-700 border-red-200"
                                : row.status === "DIFFERENT_VARIANT"
                                  ? "bg-amber-50 text-amber-800 border-amber-200"
                                  : "bg-slate-100 text-slate-600 border-slate-200"
                          }`}
                        >
                          {row.status.replace(/_/g, " ")}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="text-[11px] text-slate-500">{compareData.evidence_note}</p>
          </div>
        )}

        {/* Loading Skeletons */}
        {searching && (
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {[1, 2, 3].map((k) => (
              <div key={k} className="card p-4 space-y-3 animate-pulse">
                <div className="h-52 w-full rounded-xl bg-slate-100" />
                <div className="h-3 w-1/3 rounded bg-slate-100" />
                <div className="h-4 w-5/6 rounded bg-slate-100" />
                <div className="h-6 w-1/2 rounded bg-slate-100" />
              </div>
            ))}
          </div>
        )}

        {/* Search Results Grid */}
        {!searching && result && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold text-navy-900">
                  Search Results ({result.total_results})
                </h2>
                {result.is_demo && (
                  <span className="rounded-full border border-amber-300 bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900">
                    DEMO DATA
                  </span>
                )}
              </div>
              {result.matches.some((m) => m.match_status === "POSSIBLE_MATCH") && (
                <span className="text-xs text-amber-800 flex items-center gap-1">
                  <AlertTriangle className="h-3.5 w-3.5" />
                  Different RAM/storage variants are kept separate
                </span>
              )}
            </div>

            {result.is_demo && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
                <strong>DEMO DATA:</strong> Demo data is provided to demonstrate VERIXA&apos;s verification and comparison capabilities. It does not represent current retail prices or live availability.
              </div>
            )}

            {result.listings.length === 0 ? (
              <div className="card p-8 text-center space-y-2">
                <Package className="h-8 w-8 text-slate-400 mx-auto" />
                <div className="text-sm font-semibold text-navy-900">
                  No live listings returned for &ldquo;{result.query}&rdquo;
                </div>
                <p className="text-xs text-slate-600 max-w-lg mx-auto">
                  Authorized retailer search APIs (Amazon PA-API / Flipkart Affiliate) require partner credentials, or you can paste direct product/manufacturer URLs above, or enable the opt-in Sample Catalog for testing. VERIXA never fabricates prices or listings.
                </p>
              </div>
            ) : (
              <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
                {result.listings.map((item) => {
                  const isSelected = selectedIds.includes(item.id);
                  return (
                    <div
                      key={item.id}
                      className={`card p-4 flex flex-col justify-between gap-3 transition hover:shadow-md ${
                        isSelected ? "ring-2 ring-accent-600 border-accent-600" : ""
                      }`}
                    >
                      <div className="space-y-3">
                        {/* Image + Badges */}
                        <div className="relative h-52 w-full rounded-xl bg-[#F7F8FA] border border-slate-100 overflow-hidden flex items-center justify-center">
                          {item.image_url ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img
                              src={item.image_url}
                              alt={item.title}
                              className="h-full w-full object-contain p-3"
                            />
                          ) : (
                            <Package className="h-10 w-10 text-slate-300" />
                          )}
                          <span className="absolute top-2 left-2 rounded-md bg-white/95 border border-slate-200 px-2 py-0.5 text-[10px] font-semibold text-navy-900">
                            {item.platform}
                          </span>
                          {item.is_demo ? (
                            <span className="absolute top-2 right-2 rounded-md bg-amber-100 border border-amber-300 px-2 py-0.5 text-[10px] font-semibold text-amber-900">
                              DEMO DATA
                            </span>
                          ) : (
                            <span className="absolute top-2 right-2 rounded-md bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                              LIVE URL
                            </span>
                          )}
                        </div>

                        {/* Metadata */}
                        <div>
                          <div className="text-[11px] font-medium text-slate-500">
                            {item.brand || "Brand N/A"}
                            {item.model_number ? ` • ${item.model_number}` : ""}
                          </div>
                          <h3 className="text-sm font-semibold text-navy-900 line-clamp-2 mt-0.5">
                            {item.title}
                          </h3>
                          <div className="flex flex-wrap gap-1.5 mt-2">
                            {item.ram && (
                              <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                                {item.ram}
                              </span>
                            )}
                            {item.storage && (
                              <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                                {item.storage}
                              </span>
                            )}
                            {item.colour && (
                              <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                                {item.colour}
                              </span>
                            )}
                            {item.region_variant && (
                              <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                                {item.region_variant}
                              </span>
                            )}
                          </div>
                        </div>

                        {/* Price & Rating */}
                        <div className="flex items-baseline justify-between gap-2">
                          <div>
                            <div className="text-lg font-bold text-navy-900">
                              {formatInr(item.price_inr)}
                            </div>
                            {item.original_price_inr != null && (
                              <div className="text-[11px] text-slate-500">
                                <span className="line-through">
                                  {formatInr(item.original_price_inr)}
                                </span>
                                {item.discount_pct != null && ` (${item.discount_pct}% off)`}
                              </div>
                            )}
                          </div>
                          {item.rating != null && (
                            <div className="flex items-center gap-1 text-xs font-medium text-slate-700">
                              <Star className="h-3.5 w-3.5 text-amber-500 fill-amber-500" />
                              {item.rating}
                              {item.review_count != null && (
                                <span className="text-slate-400">({item.review_count})</span>
                              )}
                            </div>
                          )}
                        </div>

                        <div className="text-[11px] text-slate-500 space-y-0.5">
                          <div>
                            Seller: <span className="text-slate-700">{item.seller || "Not stated"}</span> •{" "}
                            <span className="text-slate-700">{item.availability}</span>
                          </div>
                          <div>Updated: {formatDate(item.fetched_at)}</div>
                        </div>
                      </div>

                      {/* Card Actions */}
                      <div className="pt-2 border-t border-slate-100 space-y-2">
                        <div className="grid grid-cols-2 gap-2">
                          <button
                            type="button"
                            onClick={() => handleViewProduct(item.id)}
                            className="rounded-lg border border-slate-200 bg-white hover:bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-navy-900"
                          >
                            View Product
                          </button>
                          <button
                            type="button"
                            onClick={() => toggleCompareId(item.id)}
                            className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                              isSelected
                                ? "border-accent-600 bg-accent-50 text-accent-700"
                                : "border-slate-200 bg-white hover:bg-slate-50 text-navy-900"
                            }`}
                          >
                            {isSelected ? "Selected ✓" : "Compare"}
                          </button>
                        </div>
                        <button
                          type="button"
                          disabled={verifyingId === item.id}
                          onClick={() => handleVerifyWithVerixa(item)}
                          className="btn-primary w-full justify-center text-xs py-2"
                        >
                          {verifyingId === item.id ? (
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
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* Product Detail Modal */}
        {(detailLoading || detailData) && (
          <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
            <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[85vh] overflow-y-auto p-6 space-y-4 shadow-xl">
              {detailLoading ? (
                <div className="py-12 flex justify-center text-slate-500">
                  <Loader2 className="h-5 w-5 animate-spin mr-2" /> Loading listing details...
                </div>
              ) : (
                detailData && (
                  <>
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className="text-xs text-slate-500">
                          {detailData.listing.platform} • {detailData.listing.brand || "Brand N/A"}
                        </div>
                        <h3 className="text-lg font-bold text-navy-900">
                          {detailData.listing.title}
                        </h3>
                      </div>
                      <button
                        type="button"
                        onClick={() => setDetailData(null)}
                        className="rounded-lg p-1.5 hover:bg-slate-100 text-slate-500"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>

                    <div className="text-xl font-bold text-navy-900">
                      {formatInr(detailData.listing.price_inr)}
                    </div>

                    {detailData.variant_warnings.length > 0 && (
                      <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 space-y-1">
                        <div className="font-semibold flex items-center gap-1.5">
                          <AlertTriangle className="h-3.5 w-3.5" /> Variant Warnings
                        </div>
                        {detailData.variant_warnings.map((w, idx) => (
                          <div key={idx}>{w}</div>
                        ))}
                      </div>
                    )}

                    {detailData.exact_retailer_matches.length > 0 && (
                      <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-3 text-xs space-y-1.5">
                        <div className="font-semibold text-emerald-900 flex items-center gap-1.5">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Exact Variant Matches on Other Retailers
                        </div>
                        {detailData.exact_retailer_matches.map((m) => (
                          <div key={m.id} className="flex items-center justify-between">
                            <span>
                              {m.platform} ({m.seller || "Seller N/A"})
                            </span>
                            <span className="font-semibold">{formatInr(m.price_inr)}</span>
                          </div>
                        ))}
                      </div>
                    )}

                    <div className="rounded-xl border border-slate-200 p-3 text-xs space-y-1.5">
                      <div className="font-semibold text-navy-900">Extracted Specifications</div>
                      <pre className="whitespace-pre-wrap text-slate-700 font-sans">
                        {detailData.listing.raw_text || "No additional text extracted."}
                      </pre>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                      {detailData.listing.product_url ? (
                        <a
                          href={detailData.listing.product_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1.5 text-xs font-medium text-accent-600 hover:underline"
                        >
                          Open Retailer Listing <ExternalLink className="h-3.5 w-3.5" />
                        </a>
                      ) : (
                        <span className="text-xs text-slate-400">No external URL</span>
                      )}
                      <button
                        type="button"
                        onClick={() => handleVerifyWithVerixa(detailData.listing)}
                        className="btn-primary text-xs"
                      >
                        <ShieldCheck className="h-3.5 w-3.5" /> Verify with VERIXA
                      </button>
                    </div>
                  </>
                )
              )}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
