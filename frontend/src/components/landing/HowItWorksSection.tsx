"use client";

import React, { useRef } from "react";
import { motion, useReducedMotion, useScroll, useTransform } from "framer-motion";
import { FileCheck2, FileSearch, ShieldCheck, UploadCloud } from "lucide-react";

const STEPS = [
  {
    num: "01",
    title: "Submit",
    desc: "Enter a product URL, paste listing text, or upload PDF, DOCX, and TXT documents.",
    icon: UploadCloud,
  },
  {
    num: "02",
    title: "Extract",
    desc: "Collect specifications, marketing claims, purchase conditions, and dates with verbatim quotes.",
    icon: FileSearch,
  },
  {
    num: "03",
    title: "Verify",
    desc: "Compare evidence, product identity, variants, freshness, and compliance formats deterministically.",
    icon: ShieldCheck,
  },
  {
    num: "04",
    title: "Understand",
    desc: "Review findings, transparent limitations, contradiction graphs, and exportable PDF reports.",
    icon: FileCheck2,
  },
];

export function HowItWorksSection() {
  const sectionRef = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start 80%", "end 55%"],
  });
  const lineScale = useTransform(scrollYProgress, [0, 1], [0, 1]);

  return (
    <section
      id="how-it-works"
      ref={sectionRef}
      className="bg-white py-20 lg:py-28 border-b border-slate-200"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl mb-16">
          <p className="text-xs font-bold uppercase tracking-widest text-accent-600 mb-3">
            How It Works
          </p>
          <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-navy-900">
            Four Clear Steps from Listing to Proof.
          </h2>
        </div>

        <div className="relative">
          {/* Connecting line (desktop horizontal) */}
          <div
            aria-hidden="true"
            className="hidden lg:block absolute left-8 right-8 top-7 h-0.5 bg-slate-200"
          />
          <motion.div
            aria-hidden="true"
            style={reduced ? { scaleX: 1 } : { scaleX: lineScale }}
            className="hidden lg:block absolute left-8 right-8 top-7 h-0.5 bg-accent-600 origin-left"
          />

          {/* Connecting line (mobile vertical) */}
          <div
            aria-hidden="true"
            className="lg:hidden absolute left-7 top-7 bottom-7 w-0.5 bg-slate-200"
          />
          <motion.div
            aria-hidden="true"
            style={reduced ? { scaleY: 1 } : { scaleY: lineScale }}
            className="lg:hidden absolute left-7 top-7 bottom-7 w-0.5 bg-accent-600 origin-top"
          />

          <ol className="grid lg:grid-cols-4 gap-10 lg:gap-8 relative">
            {STEPS.map((s, idx) => {
              const Icon = s.icon;
              return (
                <motion.li
                  key={s.num}
                  initial={reduced ? false : { opacity: 0, y: 16 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.3 }}
                  transition={{ duration: 0.5, ease: "easeOut", delay: reduced ? 0 : idx * 0.08 }}
                  className="relative flex lg:flex-col items-start gap-5"
                >
                  <div className="relative z-10 flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl border-2 border-accent-600 bg-white text-accent-600 shadow-sm">
                    <Icon className="h-6 w-6" aria-hidden="true" />
                  </div>
                  <div className="space-y-1.5 pt-1 lg:pt-0">
                    <div className="font-mono text-xs font-bold text-accent-600">
                      Step {s.num}
                    </div>
                    <h3 className="font-display text-xl font-bold text-navy-900">{s.title}</h3>
                    <p className="text-sm text-slate-600 leading-relaxed">{s.desc}</p>
                  </div>
                </motion.li>
              );
            })}
          </ol>
        </div>
      </div>
    </section>
  );
}
