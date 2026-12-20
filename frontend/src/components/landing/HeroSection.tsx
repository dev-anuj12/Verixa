"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Layers,
  Search,
  ShieldCheck,
} from "lucide-react";
import { getToken } from "@/lib/auth";
import { getStoredLocale, UI_COPY, type VerixaLocale } from "@/lib/i18n";

type HeroTab = "overview" | "claims" | "identity";

function HeroAuditPreview() {
  const [tab, setTab] = useState<HeroTab>("overview");

  return (
    <div className="mx-auto w-full max-w-4xl mt-12">
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-[0_14px_40px_rgba(23,36,58,0.08)]">
        {/* Window Top Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 border-b border-slate-200 bg-[#F7F8FA]">
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-slate-300" />
            <span className="h-2.5 w-2.5 rounded-full bg-slate-300" />
            <span className="h-2.5 w-2.5 rounded-full bg-slate-300" />
            <span className="ml-2 text-xs font-medium text-navy-900">
              VERIXA Verification Audit Preview
            </span>
          </div>
          <span className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
            Illustrative sample view
          </span>
        </div>

        {/* Product Summary Header */}
        <div className="grid md:grid-cols-12 text-left">
          {/* Mini Left Sidebar matching Reference 1 & 2 */}
          <div className="hidden md:block md:col-span-3 border-r border-slate-200 bg-[#F7F8FA] p-4 space-y-1.5">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 px-2 pb-1">
              Menu
            </div>
            {(
              [
                ["overview", "Specification Audit"],
                ["claims", "Claim Verification"],
                ["identity", "Variant & Identity"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={`w-full text-left rounded-lg px-2.5 py-2 text-xs font-medium transition ${
                  tab === key
                    ? "bg-white text-navy-900 shadow-sm border border-slate-200"
                    : "text-slate-600 hover:text-navy-900 hover:bg-white/60"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="md:col-span-9">
            <div className="p-5 sm:p-6 grid sm:grid-cols-12 gap-5 items-center border-b border-slate-100">
              <div className="sm:col-span-3 rounded-xl border border-slate-200 bg-[#F7F8FA] p-4 flex items-center justify-center h-24">
                <svg
                  viewBox="0 0 120 76"
                  className="w-full h-full max-w-[90px]"
                  fill="none"
                  aria-label="Product illustration"
                >
                  <rect x="18" y="10" width="84" height="50" rx="5" fill="#FFFFFF" stroke="#CBD5E1" strokeWidth="1.5" />
                  <rect x="23" y="15" width="74" height="40" rx="2" fill="#F7F8FA" />
                  <path d="M38 30H68M38 38H58" stroke="#94A3B8" strokeWidth="2.5" strokeLinecap="round" />
                  <circle cx="84" cy="34" r="7" fill="#EFF6FF" stroke="#315EAA" strokeWidth="1.5" />
                  <path d="M81 34L83 36L87 32" stroke="#315EAA" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
                  <path d="M8 62H112L106 68H14L8 62Z" fill="#CBD5E1" />
                </svg>
              </div>
              <div className="sm:col-span-9 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700">
                    Image &amp; Specs Extracted
                  </span>
                  <span className="rounded-full border border-accent-100 bg-accent-50 px-2.5 py-0.5 text-[11px] font-medium text-accent-600">
                    Model &amp; SKU Matched
                  </span>
                </div>
                <div className="text-base font-semibold text-navy-900">
                  Product Listing vs. Manufacturer Datasheet
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Every extracted specification, conflict, and claim links directly to verbatim quotations and source URLs. Missing specifications are never marked as contradicted.
                </p>
              </div>
            </div>

            {/* Mobile Tabs */}
            <div
              role="tablist"
              aria-label="Preview verification layers"
              className="flex md:hidden gap-2 px-5 pt-2 border-b border-slate-200 bg-white overflow-x-auto"
            >
              {(
                [
                  ["overview", "Specification Audit"],
                  ["claims", "Claim Verification"],
                  ["identity", "Variant & Identity"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  role="tab"
                  aria-selected={tab === key}
                  onClick={() => setTab(key)}
                  className={`border-b-2 px-3 py-2 text-xs font-medium whitespace-nowrap transition ${
                    tab === key
                      ? "border-accent-600 text-navy-900"
                      : "border-transparent text-slate-500 hover:text-navy-900"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

        <div className="p-5 sm:p-6 bg-white text-left space-y-3 text-xs">
          {tab === "overview" && (
            <div className="grid sm:grid-cols-2 gap-3">
              <div className="rounded-lg border border-slate-200 bg-[#F7F8FA] p-3.5 flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-navy-900">Storage: 512 GB NVMe SSD</div>
                  <div className="text-slate-600 mt-0.5">Confirmed across manufacturer &amp; seller sources</div>
                </div>
                <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700 shrink-0">
                  Consistent
                </span>
              </div>
              <div className="rounded-lg border border-red-200 bg-red-50/40 p-3.5 flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-navy-900">RAM: 8 GB vs 16 GB</div>
                  <div className="text-slate-600 mt-0.5">Seller listing disagrees with official datasheet</div>
                </div>
                <span className="rounded-full border border-red-200 bg-red-50 px-2 py-0.5 text-[10px] font-medium text-red-700 shrink-0">
                  Conflicting
                </span>
              </div>
            </div>
          )}

          {tab === "claims" && (
            <div className="grid sm:grid-cols-2 gap-3">
              <div className="rounded-lg border border-red-200 bg-red-50/40 p-3.5 flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-navy-900">&ldquo;20-hour battery life&rdquo;</div>
                  <div className="text-slate-600 mt-0.5">Manufacturer sheet states 9 hours video playback</div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-2 py-0.5 text-[10px] font-medium text-red-700 shrink-0">
                  <AlertTriangle className="h-3 w-3" /> Contradicted
                </span>
              </div>
              <div className="rounded-lg border border-emerald-200 bg-emerald-50/40 p-3.5 flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-navy-900">IEC / BIS Standard Reference</div>
                  <div className="text-slate-600 mt-0.5">Corroborated by verbatim technical clause</div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700 shrink-0">
                  <CheckCircle2 className="h-3 w-3" /> Supported
                </span>
              </div>
            </div>
          )}

          {tab === "identity" && (
            <div className="rounded-lg border border-slate-200 bg-[#F7F8FA] p-3.5 flex items-start justify-between gap-3">
              <div>
                <div className="font-semibold text-navy-900">Variant Isolation</div>
                <div className="text-slate-600 mt-0.5">
                  8 GB and 16 GB configurations or regional SKUs are separated as distinct variants instead of creating false spec conflicts.
                </div>
              </div>
              <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[10px] font-medium text-amber-800 shrink-0">
                <Layers className="h-3 w-3" /> Variant Aware
              </span>
            </div>
          )}
        </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export function HeroSection() {
  const router = useRouter();
  const [loggedIn, setLoggedIn] = useState(false);
  const [locale, setLocale] = useState<VerixaLocale>("en");
  const [heroInput, setHeroInput] = useState("");

  useEffect(() => {
    const sync = () => setLoggedIn(Boolean(getToken()));
    const syncLoc = () => setLocale(getStoredLocale());
    sync();
    syncLoc();
    window.addEventListener("verixa-auth-changed", sync);
    window.addEventListener("verixa-locale-changed", syncLoc);
    return () => {
      window.removeEventListener("verixa-auth-changed", sync);
      window.removeEventListener("verixa-locale-changed", syncLoc);
    };
  }, []);

  const verifyHref = loggedIn ? "/verify" : "/login?next=/verify";
  const exploreHref = loggedIn ? "/explore" : "/login?next=/explore";
  const copy = UI_COPY[locale];

  const handleHeroSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const val = heroInput.trim();
    if (!val) {
      router.push(exploreHref);
      return;
    }
    const isUrl = /^https?:\/\//i.test(val);
    const target = isUrl
      ? `/verify`
      : `/explore?q=${encodeURIComponent(val)}`;
    router.push(loggedIn ? target : `/login?next=${encodeURIComponent(target)}`);
  };

  return (
    <section
      id="home"
      className="bg-gradient-to-b from-[#F7F8FA] via-white to-white text-navy-900 pt-28 pb-16 lg:pt-36 lg:pb-24 border-b border-slate-200/70"
    >
      <div className="mx-auto max-w-5xl px-4 sm:px-6 lg:px-8 text-center">
        <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3.5 py-1 text-xs font-medium text-slate-600 shadow-sm mb-6">
          <ShieldCheck className="h-3.5 w-3.5 text-accent-600" aria-hidden="true" />
          <span>India-first, evidence-based product verification</span>
        </div>

        <h1 className="font-display text-3xl sm:text-5xl lg:text-[54px] font-bold tracking-tight leading-[1.1] text-navy-900 max-w-3xl mx-auto">
          Before You Buy.{" "}
          <span className="text-slate-500">Verify What You Believe.</span>
        </h1>

        <p className="mt-5 text-base sm:text-lg text-slate-600 leading-relaxed max-w-2xl mx-auto">
          {copy.heroSubtitle}
        </p>

        {/* Prominent Search Bar */}
        <form
          onSubmit={handleHeroSearch}
          className="mt-8 mx-auto max-w-2xl flex flex-col sm:flex-row gap-2.5 rounded-xl border border-slate-200 bg-white p-2 shadow-sm"
        >
          <div className="relative flex-1">
            <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={heroInput}
              onChange={(e) => setHeroInput(e.target.value)}
              placeholder="Search products or paste a product URL..."
              className="w-full rounded-lg bg-transparent pl-10 pr-3 py-2.5 text-sm text-navy-900 placeholder:text-slate-400 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            className="btn-primary rounded-lg px-5 py-2.5 text-sm font-medium shrink-0"
          >
            {copy.exploreCta}
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </form>

        {/* Primary & Secondary CTAs */}
        <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
          <Link
            href={exploreHref}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-navy-900 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-navy-800"
          >
            {copy.exploreCta}
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
          <Link
            href={verifyHref}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-5 py-2.5 text-sm font-medium text-navy-900 transition hover:bg-slate-50"
          >
            {copy.verifyCta}
          </Link>
        </div>

        <HeroAuditPreview />
      </div>
    </section>
  );
}
