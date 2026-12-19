"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { AlertTriangle, ArrowRight, FileText, History, Layers, ShieldAlert } from "lucide-react";
import { getToken } from "@/lib/auth";

const WORKFLOW_TABS = [
  {
    id: "claims",
    label: "Claim Verification",
    badge: "Contradicted / Supported / Unverified",
    tone: "red",
    icon: AlertTriangle,
    title: "Compare marketing claims directly against authoritative specs",
    desc: "Claims remain Unverified by default. A claim becomes Supported only when backed by a manufacturer/certification line or matching spec, and Contradicted only when direct evidence disagrees.",
    leftTitle: "Listing Statement",
    leftBody: "Headline value extracted verbatim with page/URL reference.",
    rightTitle: "Authoritative Datasheet",
    rightBody: "Normalized spec value pulled from official documentation for the exact matching model.",
  },
  {
    id: "identity",
    label: "Exact Product Identity",
    badge: "Variant-Aware Matching",
    tone: "blue",
    icon: Layers,
    title: "Separate regional variants before checking for conflicts",
    desc: "Brand, model, SKU, generation, colour, and region code are compared per source. Sources with different SKUs or region suffixes are excluded from spec-conflict detection.",
    leftTitle: "Target Product Identity",
    leftBody: "Baseline brand, model number, SKU, and region from your primary source.",
    rightTitle: "Secondary Source",
    rightBody: "Marked EXACT_MATCH, POSSIBLE_MATCH, VARIANT_MISMATCH, or INSUFFICIENT_INFO.",
  },
  {
    id: "ledger",
    label: "Promise Ledger",
    badge: "Immutable Snapshots",
    tone: "amber",
    icon: History,
    title: "Track changing warranties and claims across scans",
    desc: "Every verification creates a SHA-256 hashed snapshot. Re-scans produce exact added, removed, and changed diffs while normalizing whitespace-only formatting edits.",
    leftTitle: "Previous Snapshot",
    leftBody: "Timestamped specifications, claims, and verbatim quotes preserved as originally captured.",
    rightTitle: "Updated Scan",
    rightBody: "Highlights what changed — or labels VARIANT_DIFFERENCE when identity shifted.",
  },
  {
    id: "conditions",
    label: "Hidden Conditions",
    badge: "Neutral Clause Extraction",
    tone: "slate",
    icon: ShieldAlert,
    title: "Surface buried return, fee, and warranty exclusions",
    desc: "Detects restocking fees, non-returnable items, carry-in limits, and third-party terms using substring-verified quotes and neutral 'condition to be aware of' phrasing.",
    leftTitle: "Source Policy Text",
    leftBody: "Full policy paragraphs scanned with negation guards (e.g., 'no restocking fee' is skipped).",
    rightTitle: "Extracted Condition Card",
    rightBody: "Category label, plain-language note, exact quote, source title, and page location.",
  },
] as const;

export function InteractiveDemo() {
  const reduced = useReducedMotion();
  const [activeIdx, setActiveIdx] = useState(0);
  const [loggedIn, setLoggedIn] = useState(false);

  useEffect(() => {
    const sync = () => setLoggedIn(Boolean(getToken()));
    sync();
    window.addEventListener("verixa-auth-changed", sync);
    return () => window.removeEventListener("verixa-auth-changed", sync);
  }, []);

  const current = WORKFLOW_TABS[activeIdx];
  const Icon = current.icon;
  const verifyHref = loggedIn ? "/verify" : "/login?next=/verify";

  return (
    <section id="demo" className="bg-navy-950 text-white py-20 lg:py-28 border-b border-white/10">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-6 mb-10">
          <div className="max-w-2xl">
            <p className="text-xs font-bold uppercase tracking-widest text-accent-500 mb-3">
              Interactive Workflow
            </p>
            <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-white">
              How Every Verification Decision Works.
            </h2>
            <p className="mt-3 text-sm sm:text-base text-slate-300 leading-relaxed">
              Explore the four core inspection engines that turn raw product URLs and PDFs into
              structured, evidence-backed findings.
            </p>
          </div>
          <Link
            href={verifyHref}
            className="inline-flex items-center gap-2 rounded-xl bg-accent-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-accent-500 transition focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
          >
            Verify a real product
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </div>

        <div className="overflow-hidden rounded-2xl border border-white/15 bg-navy-900 shadow-2xl shadow-black/40">
          <div
            role="tablist"
            aria-label="Verification workflow modules"
            className="flex overflow-x-auto border-b border-white/10 px-4 sm:px-6 gap-2 pt-3 bg-navy-950/50"
          >
            {WORKFLOW_TABS.map((t, idx) => {
              const selected = activeIdx === idx;
              return (
                <button
                  key={t.id}
                  role="tab"
                  type="button"
                  aria-selected={selected}
                  onClick={() => setActiveIdx(idx)}
                  className={`whitespace-nowrap border-b-2 px-4 py-3 text-sm font-semibold transition focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-500 ${
                    selected
                      ? "border-accent-500 text-white"
                      : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {t.label}
                </button>
              );
            })}
          </div>

          <motion.div
            key={current.id}
            initial={reduced ? false : { opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, ease: "easeOut" }}
            className="p-6 sm:p-8 space-y-6"
          >
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-2 max-w-2xl">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-blue-200">
                  <Icon className="h-3.5 w-3.5 text-accent-500" aria-hidden="true" />
                  {current.badge}
                </span>
                <h3 className="font-display text-xl sm:text-2xl font-bold text-white">
                  {current.title}
                </h3>
                <p className="text-sm text-slate-300 leading-relaxed">{current.desc}</p>
              </div>
            </div>

            <div className="grid md:grid-cols-2 gap-4">
              <div className="rounded-xl border border-white/10 bg-navy-950/60 p-5 space-y-2">
                <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-white">
                  <FileText className="h-3.5 w-3.5 text-accent-500" aria-hidden="true" />
                  {current.leftTitle}
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">{current.leftBody}</p>
              </div>
              <div className="rounded-xl border border-accent-500/40 bg-navy-800/80 p-5 space-y-2">
                <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-white">
                  <Icon className="h-3.5 w-3.5 text-accent-500" aria-hidden="true" />
                  {current.rightTitle}
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">{current.rightBody}</p>
              </div>
            </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
