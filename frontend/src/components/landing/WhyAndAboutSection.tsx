"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  ArrowRight,
  BookOpenCheck,
  GitBranch,
  History,
  MessageSquareText,
  Scale,
  ShieldCheck,
} from "lucide-react";
import { getToken } from "@/lib/auth";

const WHY_POINTS = [
  {
    icon: ShieldCheck,
    title: "Evidence-backed findings",
    desc: "Nothing is marked Supported without direct proof, and ungrounded extracted snippets are discarded automatically.",
  },
  {
    icon: BookOpenCheck,
    title: "Source traceability",
    desc: "Every finding preserves its originating document title, page or location, URL (if any), and exact verbatim quote.",
  },
  {
    icon: GitBranch,
    title: "Variant-aware verification",
    desc: "Distinct SKUs and regional model suffixes are flagged as variants instead of creating misleading conflict alerts.",
  },
  {
    icon: Scale,
    title: "Transparent uncertainty",
    desc: "Missing information is never called deceptive, undated files are never called outdated, and unreachable checks say Unable to verify.",
  },
  {
    icon: History,
    title: "Preserved product promises",
    desc: "Immutable snapshots let you compare earlier scans against updated listings with before/after quotes.",
  },
  {
    icon: MessageSquareText,
    title: "Consumer-focused explanations",
    desc: "Summaries strictly describe computed findings in plain English — no invented specs, star scores, or hidden heuristics.",
  },
];

export function WhyAndAboutSection() {
  const reduced = useReducedMotion();
  const [loggedIn, setLoggedIn] = useState(false);

  useEffect(() => {
    const sync = () => setLoggedIn(Boolean(getToken()));
    sync();
    window.addEventListener("verixa-auth-changed", sync);
    return () => window.removeEventListener("verixa-auth-changed", sync);
  }, []);

  const verifyHref = loggedIn ? "/verify" : "/login?next=/verify";

  return (
    <>
      {/* Why VERIXA */}
      <section id="why-verixa" className="bg-slate-50 py-20 lg:py-28 border-b border-slate-200">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl mb-14">
            <p className="text-xs font-bold uppercase tracking-widest text-accent-600 mb-3">
              Why VERIXA
            </p>
            <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-navy-900">
              Built Around Proof, Not Opinions.
            </h2>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {WHY_POINTS.map((pt, idx) => {
              const Icon = pt.icon;
              return (
                <motion.div
                  key={pt.title}
                  initial={reduced ? false : { opacity: 0, y: 16 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.25 }}
                  transition={{ duration: 0.45, ease: "easeOut", delay: reduced ? 0 : idx * 0.06 }}
                  className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-3"
                >
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent-50 text-accent-600 border border-accent-100">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <h3 className="font-display text-lg font-bold text-navy-900">{pt.title}</h3>
                  <p className="text-sm text-slate-600 leading-relaxed">{pt.desc}</p>
                </motion.div>
              );
            })}
          </div>

          <p className="mt-10 rounded-xl border border-slate-200 bg-white px-5 py-4 text-sm text-slate-700 leading-relaxed max-w-3xl">
            VERIXA reports what the available evidence shows. When a source can&apos;t be reached
            or checked, it says so.
          </p>
        </div>
      </section>

      {/* About */}
      <section id="about" className="bg-white py-20 lg:py-24 border-b border-slate-200">
        <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8 text-center space-y-5">
          <p className="text-xs font-bold uppercase tracking-widest text-accent-600">
            About
          </p>
          <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-navy-900">
            Closing the Gap Between Marketing Copy and Real Evidence
          </h2>
          <p className="text-base text-slate-600 leading-relaxed">
            Online shoppers routinely compare prices and ratings while trusting product
            specifications spread across inconsistent PDFs, seller listings, and policy pages.
            VERIXA was built to make multi-source verification practical: extract the facts,
            anchor every quote to its source, keep deterministic rules in charge of every
            status, and surface uncertainty honestly so consumers can decide with confidence.
          </p>
        </div>
      </section>

      {/* Final CTA */}
      <section className="relative overflow-hidden bg-navy-950 text-white py-20 lg:py-24">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0"
          style={{
            backgroundImage:
              "radial-gradient(ellipse 65% 60% at 50% 100%, rgba(37, 99, 235, 0.25), transparent 70%)",
          }}
        />
        <div className="relative mx-auto max-w-3xl px-4 sm:px-6 lg:px-8 text-center space-y-6">
          <h2 className="font-display text-3xl sm:text-5xl font-extrabold tracking-tight leading-tight">
            Make Every Purchase an Informed Decision.
          </h2>
          <p className="text-base sm:text-lg text-slate-300">
            Verify the promises before you trust the product.
          </p>
          <div className="pt-2">
            <Link
              href={verifyHref}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-accent-600 px-7 py-3.5 text-base font-semibold text-white shadow-lg shadow-accent-600/30 transition hover:bg-accent-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
            >
              Start Verifying with VERIXA
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
