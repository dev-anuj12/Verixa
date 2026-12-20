"use client";

import React, { useEffect, useState } from "react";
import { motion, useReducedMotion } from "framer-motion";

interface FeatureSpec {
  id: string;
  num: string;
  title: string;
  desc: string;
  visual: React.ReactNode;
}

const FEATURES: FeatureSpec[] = [
  {
    id: "f-identity",
    num: "01",
    title: "Exact Product Identity",
    desc: "Extracts brand, model, SKU, generation, colour, and region code per source. Non-matching regional variants are flagged VARIANT MISMATCH and excluded from conflict checks.",
    visual: (
      <div className="space-y-2 text-xs font-mono">
        <div className="flex justify-between rounded-lg bg-slate-50 border border-slate-200 px-3 py-2">
          <span className="text-slate-500">Brand</span>
          <span className="text-emerald-700 font-semibold">Brand A = Brand A</span>
        </div>
        <div className="flex justify-between rounded-lg bg-slate-50 border border-slate-200 px-3 py-2">
          <span className="text-slate-500">Model</span>
          <span className="text-emerald-700 font-semibold">MOD-100 = MOD-100</span>
        </div>
        <div className="flex justify-between rounded-lg bg-red-50 border border-red-200 px-3 py-2">
          <span className="text-red-700 font-medium">Region SKU</span>
          <span className="text-red-700 font-bold">Region A ≠ Region B</span>
        </div>
      </div>
    ),
  },
  {
    id: "f-ledger",
    num: "02",
    title: "Promise Ledger",
    desc: "Captures immutable timestamped snapshots hashed with SHA-256. Every new scan diffs against the previous promise with exact before/after quotes.",
    visual: (
      <div className="relative pl-5 space-y-3 border-l-2 border-slate-200 text-xs">
        <div className="relative rounded-lg bg-slate-50 border border-slate-200 p-2.5">
          <span className="absolute -left-[25px] top-3 h-2.5 w-2.5 rounded-full bg-slate-400" />
          <div className="text-[10px] text-slate-500">Snapshot #1</div>
          <div className="font-medium text-navy-900">Warranty: 1 year limited</div>
        </div>
        <div className="relative rounded-lg bg-amber-50 border border-amber-200 p-2.5">
          <span className="absolute -left-[25px] top-3 h-2.5 w-2.5 rounded-full bg-amber-500" />
          <div className="flex items-center justify-between">
            <span className="text-[10px] text-amber-800">Snapshot #2</span>
            <span className="rounded bg-amber-200/70 px-1.5 py-0.5 text-[10px] font-bold text-amber-900">changed</span>
          </div>
          <div className="font-medium text-navy-900">Warranty: 2 years limited</div>
        </div>
        <div className="flex gap-2 text-[10px] font-semibold">
          <span className="rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5">added</span>
          <span className="rounded-full bg-red-50 text-red-700 border border-red-200 px-2 py-0.5">removed</span>
          <span className="rounded-full bg-amber-50 text-amber-800 border border-amber-200 px-2 py-0.5">changed</span>
        </div>
      </div>
    ),
  },
  {
    id: "f-claims",
    num: "03",
    title: "AI Claim Verification",
    desc: "Checks safety, battery, and marketing claims against authoritative evidence. Default status is always Unverified until direct proof is found.",
    visual: (
      <div className="space-y-2.5">
        <div className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm flex items-center justify-between gap-3">
          <div>
            <div className="text-xs font-semibold text-navy-900">&ldquo;Military-grade durability&rdquo;</div>
            <div className="text-[11px] text-slate-500">No MIL-STD reference cited</div>
          </div>
          <span className="rotate-[-4deg] rounded-md border-2 border-amber-500 bg-amber-50 px-2.5 py-1 text-[10px] font-extrabold uppercase tracking-wider text-amber-800">
            Unverified
          </span>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm flex items-center justify-between gap-3">
          <div>
            <div className="text-xs font-semibold text-navy-900">&ldquo;IP-rated splash resistant&rdquo;</div>
            <div className="text-[11px] text-slate-500">IEC 60529 / IP53 in datasheet</div>
          </div>
          <span className="rotate-[-3deg] rounded-md border-2 border-emerald-600 bg-emerald-50 px-2.5 py-1 text-[10px] font-extrabold uppercase tracking-wider text-emerald-700">
            Supported
          </span>
        </div>
      </div>
    ),
  },
  {
    id: "f-conflicts",
    num: "04",
    title: "Spec Conflict Detection",
    desc: "Normalizes GB/TB, months/years, hours, and currency across matching variants so real disagreements stand out immediately.",
    visual: (
      <div className="grid grid-cols-2 gap-2 text-xs">
        <div className="rounded-lg bg-slate-50 border border-slate-200 p-2.5 font-medium text-slate-500">Manufacturer PDF</div>
        <div className="rounded-lg bg-slate-50 border border-slate-200 p-2.5 font-medium text-slate-500">Seller Brochure</div>
        <div className="rounded-lg bg-emerald-50/60 border border-emerald-200 p-2.5 text-navy-900">512 GB SSD</div>
        <div className="rounded-lg bg-emerald-50/60 border border-emerald-200 p-2.5 text-navy-900">512 GB SSD</div>
        <div className="rounded-lg bg-red-50 border border-red-300 p-2.5 font-bold text-red-700">16 GB RAM</div>
        <div className="rounded-lg bg-red-50 border border-red-300 p-2.5 font-bold text-red-700">8 GB RAM</div>
      </div>
    ),
  },
  {
    id: "f-conditions",
    num: "05",
    title: "Hidden Condition Detector",
    desc: "Finds restocking fees, non-returnable items, carry-in exclusions, and third-party terms buried in long policy paragraphs — using neutral, factual wording.",
    visual: (
      <div className="space-y-2.5 text-xs">
        <p className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-slate-500 leading-relaxed">
          Standard delivery applies within 5 business days.{" "}
          <mark className="rounded bg-amber-200/80 px-1 py-0.5 font-medium text-navy-900">
            Opened items incur a 15% restocking fee.
          </mark>{" "}
          Accessories ship separately.
        </p>
        <div className="rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2 flex items-center justify-between">
          <span className="font-semibold text-navy-900">Condition to be aware of</span>
          <span className="text-[10px] font-bold uppercase text-amber-800">Extra charge</span>
        </div>
      </div>
    ),
  },
  {
    id: "f-trace",
    num: "06",
    title: "Evidence Traceability",
    desc: "Every finding is guarded by a strict verbatim substring check. Unverified model quotes are discarded before reaching the database.",
    visual: (
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 text-[11px]">
        <div className="rounded-lg bg-navy-900 text-white px-3 py-2.5 font-semibold shrink-0">Result: 9h</div>
        <div className="hidden sm:block h-0.5 flex-1 bg-accent-600" aria-hidden="true" />
        <div className="rounded-lg border border-accent-200 bg-accent-50 px-3 py-2 font-mono text-navy-900">
          &ldquo;Battery: 9 hours&rdquo;
        </div>
        <div className="hidden sm:block h-0.5 flex-1 bg-accent-600" aria-hidden="true" />
        <div className="rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-slate-700 shrink-0">
          Sheet.pdf · p.1
        </div>
      </div>
    ),
  },
  {
    id: "f-network",
    num: "07",
    title: "Contradiction Network",
    desc: "Interactive graph mapping each claim to supporting sources, contradicting sources, and missing-evidence nodes — plus an accessible list view.",
    visual: (
      <svg viewBox="0 0 300 130" className="w-full h-32" aria-label="Claim contradiction graph preview">
        <line x1="65" y1="30" x2="150" y2="65" stroke="#16A34A" strokeWidth="2" />
        <line x1="65" y1="100" x2="150" y2="65" stroke="#DC2626" strokeWidth="2" strokeDasharray="4 3" />
        <line x1="150" y1="65" x2="238" y2="65" stroke="#64748B" strokeWidth="1.5" strokeDasharray="3 3" />
        <rect x="10" y="16" width="84" height="28" rx="7" fill="#ECFDF5" stroke="#16A34A" strokeWidth="1.5" />
        <text x="52" y="34" textAnchor="middle" fontSize="10" fontWeight="700" fill="#166534">Supports</text>
        <rect x="10" y="86" width="84" height="28" rx="7" fill="#FEF2F2" stroke="#DC2626" strokeWidth="1.5" />
        <text x="52" y="104" textAnchor="middle" fontSize="10" fontWeight="700" fill="#991B1B">Contradicts</text>
        <rect x="116" y="49" width="76" height="32" rx="8" fill="#0F172A" />
        <text x="154" y="69" textAnchor="middle" fontSize="10" fontWeight="700" fill="#FFFFFF">Claim</text>
        <rect x="212" y="49" width="78" height="32" rx="8" fill="#F1F5F9" stroke="#CBD5E1" strokeWidth="1.5" />
        <text x="251" y="69" textAnchor="middle" fontSize="9.5" fontWeight="600" fill="#475569">Missing info</text>
      </svg>
    ),
  },
  {
    id: "f-certs",
    num: "08",
    title: "BIS / ISI / CRS Checks",
    desc: "Extracts and validates registration formats, links directly to official public portals, and matches manual records. Missing API access honestly reports Unable to verify.",
    visual: (
      <div className="space-y-2.5 text-[11px]">
        <div className="flex flex-wrap items-center gap-1.5 font-semibold text-navy-900">
          <span className="rounded-md bg-slate-100 border border-slate-200 px-2.5 py-1">Format check</span>
          <span className="text-slate-400">→</span>
          <span className="rounded-md bg-blue-50 border border-blue-200 px-2.5 py-1 text-accent-700">Official record</span>
          <span className="text-slate-400">→</span>
          <span className="rounded-md bg-slate-200 border border-slate-300 px-2.5 py-1 text-slate-800">Unable to verify</span>
        </div>
        <div className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-slate-600 font-mono">
          R-41098234 · No open public API → manual portal link provided
        </div>
      </div>
    ),
  },
  {
    id: "f-complaints",
    num: "09",
    title: "Complaint Patterns",
    desc: "Groups uploaded reviews by taxonomy (battery, overheating, durability, performance, display, support) with deduplication, negation checks, and customer-reported labels.",
    visual: (
      <div className="space-y-2 text-xs">
        <div className="flex justify-between text-[10px] text-slate-500">
          <span>Recurring mentions</span>
          <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 font-semibold text-amber-800">
            customer-reported
          </span>
        </div>
        {[
          { label: "Battery", w: "85%", n: 12 },
          { label: "Overheating", w: "62%", n: 8 },
          { label: "Support", w: "30%", n: 4 },
        ].map((b) => (
          <div key={b.label} className="flex items-center gap-2">
            <span className="w-20 text-[11px] font-medium text-navy-900">{b.label}</span>
            <div className="flex-1 h-2.5 rounded-full bg-slate-100 overflow-hidden">
              <div className="h-full rounded-full bg-accent-600" style={{ width: b.w }} />
            </div>
            <span className="w-6 text-right text-[11px] font-bold text-slate-700">{b.n}</span>
          </div>
        ))}
      </div>
    ),
  },
  {
    id: "f-vault",
    num: "10",
    title: "Evidence Vault",
    desc: "Owner-scoped archive organized by product and date. Invoices, warranty cards, immutable snapshots, and generated PDF reports are stored with SHA-256 hashes.",
    visual: (
      <div className="grid grid-cols-3 gap-2 text-[10px]">
        {[
          { folder: "Reports", file: "aero14.pdf" },
          { folder: "Snapshots", file: "rev2.sha" },
          { folder: "Invoices", file: "order.pdf" },
        ].map((it) => (
          <div key={it.folder} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 space-y-1">
            <div className="h-1.5 w-8 rounded-sm bg-accent-600" />
            <div className="font-bold text-navy-900">{it.folder}</div>
            <div className="font-mono text-slate-500 truncate">{it.file}</div>
          </div>
        ))}
      </div>
    ),
  },
  {
    id: "f-limits",
    num: "11",
    title: "Confidence & Limitations",
    desc: "Reports transparent counts and ratios (reachable sources, undated files, missing fields) kept visibly separate from whether an individual claim is true.",
    visual: (
      <div className="space-y-2.5 text-xs">
        <div>
          <div className="flex justify-between mb-1 text-[11px]">
            <span className="font-semibold text-navy-900">Evidence coverage</span>
            <span className="font-bold text-accent-700">4 of 6 sources reachable</span>
          </div>
          <div className="h-2.5 rounded-full bg-slate-100 overflow-hidden">
            <div className="h-full w-2/3 rounded-full bg-accent-600" />
          </div>
        </div>
        <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 py-1.5 text-[11px] text-slate-600">
          Kept separate from &ldquo;Is the claim true?&rdquo; — no invented trust scores.
        </div>
      </div>
    ),
  },
  {
    id: "f-compare",
    num: "12",
    title: "Multi-Product Comparison",
    desc: "Places 2–3 verified products on the exact same parameter grid. Absent values display Not available honestly instead of zeros or guesses.",
    visual: (
      <table className="w-full text-[11px] border border-slate-200 rounded-lg overflow-hidden">
        <thead className="bg-navy-900 text-white">
          <tr>
            <th className="px-2 py-1.5 text-left font-medium">Spec</th>
            <th className="px-2 py-1.5 text-left font-medium">Product A</th>
            <th className="px-2 py-1.5 text-left font-medium">Product B</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 bg-white">
          <tr>
            <td className="px-2 py-1.5 text-slate-500">RAM</td>
            <td className="px-2 py-1.5 font-semibold text-red-700">Conflict</td>
            <td className="px-2 py-1.5 font-semibold text-navy-900">Verified</td>
          </tr>
          <tr>
            <td className="px-2 py-1.5 text-slate-500">OS</td>
            <td className="px-2 py-1.5 italic text-slate-400">Not available</td>
            <td className="px-2 py-1.5 font-semibold text-navy-900">Present</td>
          </tr>
        </tbody>
      </table>
    ),
  },
];

const MODULE_GROUPS = [
  { id: "all", label: "All 12 Modules", nums: null },
  { id: "identity", label: "Identity & Ledger", nums: ["01", "02"] },
  { id: "specs", label: "Specs & Claims", nums: ["03", "04", "06", "07"] },
  { id: "conditions", label: "Conditions & Certs", nums: ["05", "08", "09"] },
  { id: "vault", label: "Evidence & Comparison", nums: ["10", "11", "12"] },
] as const;

export function SolutionSection() {
  const reduced = useReducedMotion();
  const [activeId, setActiveId] = useState(FEATURES[0].id);
  const [groupFilter, setGroupFilter] = useState<string>("all");

  useEffect(() => {
    const els = FEATURES.map((f) => document.getElementById(f.id)).filter(
      (el): el is HTMLElement => el !== null
    );
    if (els.length === 0) return;

    const io = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible[0]?.target.id) {
          setActiveId(visible[0].target.id);
        }
      },
      { rootMargin: "-25% 0px -55% 0px", threshold: 0.1 }
    );
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);

  return (
    <section id="features" className="bg-slate-50 py-20 lg:py-28 border-b border-slate-200">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl mb-14">
          <p className="text-xs font-bold uppercase tracking-widest text-accent-600 mb-3">
            The Solution
          </p>
          <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-navy-900">
            One Platform. Multiple Layers of Verification.
          </h2>
          <p className="mt-4 text-base text-slate-600 leading-relaxed">
            Twelve coordinated, evidence-backed checks — AI handles extraction and explanation,
            while deterministic Python code computes every status, count, and diff.
          </p>
          <div className="mt-6 flex flex-wrap gap-2">
            {MODULE_GROUPS.map((g) => (
              <button
                key={g.id}
                type="button"
                onClick={() => setGroupFilter(g.id)}
                className={`rounded-lg px-3.5 py-1.5 text-xs font-medium border transition ${
                  groupFilter === g.id
                    ? "bg-navy-900 text-white border-navy-900"
                    : "bg-white text-slate-600 border-slate-200 hover:border-slate-300"
                }`}
              >
                {g.label}
              </button>
            ))}
          </div>
        </div>

        <div className="grid lg:grid-cols-12 gap-10">
          {/* Sticky scrollspy rail (desktop) */}
          <aside className="hidden lg:block lg:col-span-3" aria-label="Feature index">
            <div className="sticky top-28 space-y-1">
              {FEATURES.filter((f) => {
                const grp = MODULE_GROUPS.find((g) => g.id === groupFilter);
                return !grp?.nums || (grp.nums as readonly string[]).includes(f.num);
              }).map((f) => {
                const isActive = activeId === f.id;
                return (
                  <a
                    key={f.id}
                    href={`#${f.id}`}
                    className={`flex items-center gap-2.5 rounded-lg px-3 py-1.5 text-xs transition ${
                      isActive
                        ? "bg-white text-accent-700 font-semibold shadow-sm border border-slate-200"
                        : "text-slate-500 hover:text-navy-900 hover:bg-white/60 border border-transparent"
                    }`}
                  >
                    <span className="font-mono text-[10px] opacity-70">{f.num}</span>
                    <span className="truncate">{f.title}</span>
                  </a>
                );
              })}
            </div>
          </aside>

          {/* Alternating feature rows */}
          <div className="lg:col-span-9 space-y-10">
            {FEATURES.filter((f) => {
              const grp = MODULE_GROUPS.find((g) => g.id === groupFilter);
              return !grp?.nums || (grp.nums as readonly string[]).includes(f.num);
            }).map((f, idx) => {
              const flip = idx % 2 === 1;
              return (
                <motion.div
                  key={f.id}
                  id={f.id}
                  initial={reduced ? false : { opacity: 0, y: 18 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.25 }}
                  transition={{ duration: 0.5, ease: "easeOut" }}
                  className="scroll-mt-28 rounded-2xl border border-slate-200 bg-white p-6 sm:p-8 shadow-sm grid md:grid-cols-12 gap-6 items-center"
                >
                  <div className={`md:col-span-6 space-y-2.5 ${flip ? "md:order-2" : ""}`}>
                    <span className="inline-block font-mono text-xs font-bold text-accent-600">
                      {f.num}
                    </span>
                    <h3 className="font-display text-xl font-bold text-navy-900">{f.title}</h3>
                    <p className="text-sm text-slate-600 leading-relaxed">{f.desc}</p>
                  </div>
                  <div className={`md:col-span-6 ${flip ? "md:order-1" : ""}`}>
                    <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-4">
                      {f.visual}
                    </div>
                  </div>
                </motion.div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
