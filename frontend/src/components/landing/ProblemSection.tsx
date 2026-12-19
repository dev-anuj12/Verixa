"use client";

import React from "react";
import { motion, useReducedMotion } from "framer-motion";

const PROBLEMS = [
  {
    title: "Misleading claims",
    body: "Bold headlines like \"20-hour battery\" often exceed the manufacturer's own datasheet figures.",
    icon: (
      <svg viewBox="0 0 40 40" className="h-10 w-10" fill="none" aria-hidden="true">
        <rect x="4" y="6" width="32" height="28" rx="6" className="fill-red-50 stroke-red-200" strokeWidth="1.5" />
        <path d="M13 24L18 18L22 22L28 14" stroke="#DC2626" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="28" cy="14" r="2.5" fill="#DC2626" />
      </svg>
    ),
  },
  {
    title: "Conflicting specifications",
    body: "Retailer brochures, product pages, and official PDFs frequently disagree on RAM, storage, or battery.",
    icon: (
      <svg viewBox="0 0 40 40" className="h-10 w-10" fill="none" aria-hidden="true">
        <rect x="4" y="10" width="14" height="20" rx="3" className="fill-amber-50 stroke-amber-300" strokeWidth="1.5" />
        <rect x="22" y="10" width="14" height="20" rx="3" className="fill-red-50 stroke-red-300" strokeWidth="1.5" />
        <path d="M17 20H23" stroke="#D97706" strokeWidth="2" strokeLinecap="round" />
        <path d="M20 15V25" stroke="#DC2626" strokeWidth="1.5" strokeDasharray="2 2" />
      </svg>
    ),
  },
  {
    title: "Hidden warranty conditions",
    body: "Restocking fees, non-returnable items, and carry-in exclusions sit buried deep inside fine print.",
    icon: (
      <svg viewBox="0 0 40 40" className="h-10 w-10" fill="none" aria-hidden="true">
        <path d="M20 6L9 10.5V19.5C9 26.2 13.7 31.3 20 33.5C26.3 31.3 31 26.2 31 19.5V10.5L20 6Z" className="fill-slate-100 stroke-slate-300" strokeWidth="1.5" />
        <line x1="14" y1="18" x2="26" y2="18" stroke="#64748B" strokeWidth="2" strokeLinecap="round" />
        <line x1="14" y1="23" x2="22" y2="23" stroke="#D97706" strokeWidth="2" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    title: "Missing information",
    body: "Key details like OS, warranty length, or model SKU are quietly omitted — leaving buyers guessing.",
    icon: (
      <svg viewBox="0 0 40 40" className="h-10 w-10" fill="none" aria-hidden="true">
        <rect x="6" y="8" width="28" height="24" rx="5" className="fill-slate-100 stroke-slate-300" strokeWidth="1.5" strokeDasharray="4 3" />
        <path d="M17.5 17C17.5 15.6 18.6 14.5 20 14.5C21.4 14.5 22.5 15.6 22.5 17C22.5 18.3 21.5 19 20.5 19.4C20.2 19.5 20 19.8 20 20.2V21.5" stroke="#475569" strokeWidth="2" strokeLinecap="round" />
        <circle cx="20" cy="25" r="1.2" fill="#475569" />
      </svg>
    ),
  },
  {
    title: "Unverified certifications",
    body: "Compliance numbers and safety claims appear with no linked official record or standard reference.",
    icon: (
      <svg viewBox="0 0 40 40" className="h-10 w-10" fill="none" aria-hidden="true">
        <circle cx="20" cy="18" r="10" className="fill-blue-50 stroke-blue-300" strokeWidth="1.5" />
        <path d="M15 26L13 34L20 30L27 34L25 26" stroke="#2563EB" strokeWidth="1.5" strokeLinejoin="round" />
        <circle cx="20" cy="18" r="3" fill="#2563EB" opacity="0.25" />
        <path d="M17 18H23" stroke="#2563EB" strokeWidth="2" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    title: "Changing seller promises",
    body: "Warranty terms and headline claims can shift quietly between visits with no visible revision log.",
    icon: (
      <svg viewBox="0 0 40 40" className="h-10 w-10" fill="none" aria-hidden="true">
        <rect x="6" y="10" width="28" height="20" rx="4" className="fill-amber-50 stroke-amber-200" strokeWidth="1.5" />
        <path d="M13 17H24M21 14L24 17L21 20" stroke="#D97706" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M27 23H16M19 20L16 23L19 26" stroke="#0F172A" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
];

export function ProblemSection() {
  const reduced = useReducedMotion();

  return (
    <section className="bg-white py-20 lg:py-28 border-b border-slate-200">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl mb-14">
          <p className="text-xs font-bold uppercase tracking-widest text-accent-600 mb-3">
            The Problem
          </p>
          <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-navy-900">
            What You See Isn&apos;t Always What You Get.
          </h2>
          <p className="mt-4 text-base text-slate-600 leading-relaxed">
            Product listings pull copy from marketing decks, third-party sellers, and outdated
            brochures. Before you buy, six blind spots consistently trip up careful shoppers.
          </p>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {PROBLEMS.map((item, idx) => (
            <motion.div
              key={item.title}
              initial={reduced ? false : { opacity: 0, y: 18 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.5, ease: "easeOut", delay: reduced ? 0 : idx * 0.07 }}
              className="group rounded-2xl border border-slate-200 bg-slate-50/60 p-6 transition hover:bg-white hover:shadow-md hover:border-slate-300"
            >
              <div className="mb-4 inline-flex transition-transform duration-300 group-hover:scale-105">
                {item.icon}
              </div>
              <h3 className="font-display text-lg font-bold text-navy-900">{item.title}</h3>
              <p className="mt-2 text-sm text-slate-600 leading-relaxed">{item.body}</p>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
