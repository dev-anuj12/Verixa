"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertTriangle,
  ArrowDown,
  ArrowRight,
  CheckCircle2,
  FileText,
  Layers,
  ShieldCheck,
} from "lucide-react";
import { getToken } from "@/lib/auth";
import { getStoredLocale, UI_COPY, type VerixaLocale } from "@/lib/i18n";

type HeroTab = "overview" | "claims" | "identity";

function HeroInteractiveProductCard() {
  const prefersReduced = useReducedMotion();
  const [tab, setTab] = useState<HeroTab>("overview");

  return (
    <div className="relative mx-auto w-full max-w-[560px]">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -inset-6 rounded-[2rem] opacity-60"
        style={{
          background:
            "radial-gradient(circle at 50% 45%, rgba(37, 99, 235, 0.24), rgba(15, 23, 42, 0) 70%)",
        }}
      />

      <div className="relative overflow-hidden rounded-2xl border border-white/15 bg-navy-900/90 backdrop-blur-xl shadow-2xl shadow-black/50">
        {/* Top bar */}
        <div className="flex items-center justify-between gap-2 px-5 py-3.5 border-b border-white/10 bg-navy-950/60">
          <div className="flex items-center gap-1.5" aria-hidden="true">
            <span className="h-2.5 w-2.5 rounded-full bg-slate-600" />
            <span className="h-2.5 w-2.5 rounded-full bg-slate-600" />
            <span className="h-2.5 w-2.5 rounded-full bg-slate-600" />
            <span className="ml-2 text-[11px] font-medium text-slate-300">
              Product Verification Workspace
            </span>
          </div>
          <span className="rounded-full border border-blue-400/30 bg-blue-500/10 px-2.5 py-0.5 text-[10px] font-semibold text-blue-200">
            Interface preview
          </span>
        </div>

        {/* Product header with custom vector device silhouette */}
        <div className="p-5 sm:p-6 grid sm:grid-cols-12 gap-4 items-center border-b border-white/10">
          <div className="sm:col-span-4 rounded-xl border border-white/10 bg-navy-950/80 p-3 flex items-center justify-center h-28">
            <svg
              viewBox="0 0 120 76"
              className="w-full h-full max-w-[110px]"
              fill="none"
              aria-label="Product silhouette illustration"
            >
              <rect
                x="18"
                y="10"
                width="84"
                height="50"
                rx="5"
                fill="#1E293B"
                stroke="#3B82F6"
                strokeWidth="1.5"
              />
              <rect x="23" y="15" width="74" height="40" rx="2" fill="#0F172A" />
              <path d="M40 31H72M40 38H62" stroke="#475569" strokeWidth="2.5" strokeLinecap="round" />
              <circle cx="84" cy="35" r="7" fill="rgba(59,130,246,0.2)" stroke="#3B82F6" strokeWidth="1.5" />
              <path d="M81 35L83 37L87 33" stroke="#60A5FA" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M8 62H112L106 68H14L8 62Z" fill="#334155" />
            </svg>
          </div>
          <div className="sm:col-span-8 space-y-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="rounded-full border border-emerald-400/40 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-200">
                Image extracted
              </span>
              <span className="rounded-full border border-blue-400/40 bg-blue-500/15 px-2 py-0.5 text-[10px] font-semibold text-blue-200">
                SKU matched
              </span>
            </div>
            <div className="text-base font-bold text-white font-display">
              Submitted Product URL or Datasheet
            </div>
            <div className="text-[11px] text-slate-400 leading-relaxed">
              Extracts product image, brand, SKU, price, and specs automatically — anchored to verbatim source quotes.
            </div>
          </div>
        </div>

        {/* Interactive workspace tabs */}
        <div
          role="tablist"
          aria-label="Preview verification layers"
          className="flex gap-1 px-5 pt-3 border-b border-white/10"
        >
          {(
            [
              ["overview", "Specs"],
              ["claims", "Claims"],
              ["identity", "Identity"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={tab === key}
              onClick={() => setTab(key)}
              className={`border-b-2 px-3 py-2 text-xs font-semibold transition focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-500 ${
                tab === key
                  ? "border-accent-500 text-white"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <motion.div
          key={tab}
          initial={prefersReduced ? false : { opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, ease: "easeOut" }}
          className="p-5 space-y-2.5 text-xs min-h-[158px]"
        >
          {tab === "overview" && (
            <>
              <div className="grid grid-cols-2 gap-2.5">
                <div className="rounded-lg border border-red-400/40 bg-red-500/10 p-3">
                  <div className="text-[10px] uppercase text-red-200 font-semibold">Memory (RAM)</div>
                  <div className="text-sm font-bold text-white mt-0.5">Conflict flagged</div>
                  <div className="text-[11px] text-slate-300">Official vs seller disagree</div>
                </div>
                <div className="rounded-lg border border-emerald-400/40 bg-emerald-500/10 p-3">
                  <div className="text-[10px] uppercase text-emerald-200 font-semibold">Storage</div>
                  <div className="text-sm font-bold text-white mt-0.5">Consistent</div>
                  <div className="text-[11px] text-slate-300">Matches across sources</div>
                </div>
              </div>
              <div className="rounded-lg border border-white/10 bg-navy-950/60 px-3 py-2 flex items-center justify-between text-[11px] text-slate-300">
                <span className="inline-flex items-center gap-1.5">
                  <FileText className="h-3.5 w-3.5 text-accent-500" />
                  Every card expands to its verbatim quote &amp; source page
                </span>
                <span className="text-slate-400">PDF / URL</span>
              </div>
            </>
          )}

          {tab === "claims" && (
            <>
              <div className="rounded-lg border border-red-400/35 bg-red-500/10 p-3 flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-white">Headline exceeds datasheet figure</div>
                  <div className="text-[11px] text-slate-300 mt-0.5">Both verbatim quotes linked for side-by-side inspection.</div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full bg-red-500/20 border border-red-400/40 px-2 py-0.5 text-[10px] font-semibold text-red-200 shrink-0">
                  <AlertTriangle className="h-3 w-3" /> Contradicted
                </span>
              </div>
              <div className="rounded-lg border border-emerald-400/35 bg-emerald-500/10 p-3 flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-white">Standard-backed claim</div>
                  <div className="text-[11px] text-slate-300 mt-0.5">Corroborated by authoritative source specification.</div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 border border-emerald-400/40 px-2 py-0.5 text-[10px] font-semibold text-emerald-200 shrink-0">
                  <CheckCircle2 className="h-3 w-3" /> Supported
                </span>
              </div>
            </>
          )}

          {tab === "identity" && (
            <>
              <div className="rounded-lg border border-blue-400/35 bg-blue-500/10 p-3 flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-white">Regional SKU suffix differs</div>
                  <div className="text-[11px] text-slate-300 mt-0.5">
                    Isolated as a separate variant instead of polluting spec-conflict checks.
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full bg-blue-500/20 border border-blue-400/40 px-2 py-0.5 text-[10px] font-semibold text-blue-200 shrink-0">
                  <Layers className="h-3 w-3" /> Variant
                </span>
              </div>
              <div className="rounded-lg border border-white/10 bg-navy-950/60 px-3 py-2 text-[11px] text-slate-300">
                Missing SKU or region data is reported honestly as <strong>Insufficient info</strong> — never deceptive.
              </div>
            </>
          )}
        </motion.div>
      </div>
    </div>
  );
}

export function HeroSection() {
  const [loggedIn, setLoggedIn] = useState(false);
  const [locale, setLocale] = useState<VerixaLocale>("en");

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

  return (
    <section
      id="home"
      className="relative overflow-hidden bg-navy-950 text-white pt-32 pb-20 lg:pt-40 lg:pb-28"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          backgroundImage:
            "radial-gradient(ellipse 70% 50% at 20% 0%, rgba(37, 99, 235, 0.22), transparent 60%), radial-gradient(ellipse 50% 45% at 85% 30%, rgba(59, 130, 246, 0.14), transparent 65%)",
        }}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 opacity-[0.06]"
        style={{
          backgroundImage: "radial-gradient(#94A3B8 1px, transparent 1px)",
          backgroundSize: "28px 28px",
        }}
      />

      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 grid lg:grid-cols-12 gap-12 lg:gap-10 items-center">
        <div className="lg:col-span-6 space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-blue-400/30 bg-blue-500/10 px-3.5 py-1 text-xs font-medium text-blue-200">
            <ShieldCheck className="h-3.5 w-3.5 text-accent-500" aria-hidden="true" />
            <span>Evidence-driven product verification</span>
          </div>

          <h1 className="font-display text-3xl sm:text-5xl lg:text-[56px] font-extrabold tracking-tight leading-[1.08] text-white">
            {copy.heroTitlePrefix}{" "}
            <span className="text-accent-500">{copy.heroTitleAccent}</span>
          </h1>

          <p className="text-base sm:text-lg text-slate-300 leading-relaxed max-w-xl">
            {copy.heroSubtitle}
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Link
              href={exploreHref}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-accent-600 px-6 py-3 text-sm sm:text-base font-semibold text-white shadow-lg shadow-accent-600/25 transition hover:bg-accent-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
            >
              {copy.exploreCta}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link
              href={verifyHref}
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-white/20 bg-white/5 px-6 py-3 text-sm sm:text-base font-semibold text-white transition hover:bg-white/10 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-500"
            >
              {copy.verifyCta}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>

          <p className="text-xs font-medium tracking-wide text-slate-400 pt-1">
            Real product images &middot; Extracted specs &middot; Verbatim source evidence
          </p>
        </div>

        <div className="lg:col-span-6">
          <HeroInteractiveProductCard />
        </div>
      </div>
    </section>
  );
}
