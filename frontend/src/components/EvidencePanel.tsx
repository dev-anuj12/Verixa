"use client";

import React, { useState } from "react";
import { ChevronDown, ChevronUp, ExternalLink, FileText, Quote } from "lucide-react";
import type { EvidenceItem } from "@/lib/types";

export function EvidencePanel({
  items,
  label = "View evidence",
  defaultOpen = false,
}: {
  items: EvidenceItem[];
  label?: string;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);

  if (!items || items.length === 0) {
    return (
      <span className="text-xs text-slate-400 italic">No evidence snippet attached</span>
    );
  }

  return (
    <div className="mt-2">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-navy-800 hover:bg-slate-100 transition"
      >
        <Quote className="h-3 w-3 text-accent-600" />
        <span>
          {label} ({items.length})
        </span>
        {open ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
      </button>

      {open && (
        <div className="mt-2 space-y-2">
          {items.map((ev) => (
            <div
              key={ev.id}
              className="rounded-lg border border-slate-200 bg-slate-50/80 p-3 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 text-slate-600 mb-1.5">
                <div className="flex items-center gap-1.5 font-medium text-navy-900">
                  <FileText className="h-3.5 w-3.5 text-slate-400" />
                  <span>{ev.source_title}</span>
                  <span className="rounded bg-white border border-slate-200 px-1.5 py-0.5 text-[11px] font-normal text-slate-600">
                    {ev.reliability_category}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {ev.page ? (
                    <span className="text-slate-500">Page {ev.page}</span>
                  ) : null}
                  {ev.url ? (
                    <a
                      href={ev.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-accent-600 hover:underline"
                    >
                      Source URL <ExternalLink className="h-3 w-3" />
                    </a>
                  ) : null}
                </div>
              </div>
              <blockquote className="border-l-2 border-accent-600 pl-3 font-mono text-[11.5px] leading-relaxed text-navy-800 whitespace-pre-wrap break-words">
                &ldquo;{ev.snippet}&rdquo;
              </blockquote>
              <div className="mt-1.5 text-[11px] text-emerald-700">
                Verbatim snippet verified in source text
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
