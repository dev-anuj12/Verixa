import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  HelpCircle,
  Info,
  Layers,
  MinusCircle,
  ShieldCheck,
  XCircle,
} from "lucide-react";

type BadgeVariant = {
  className: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
};

const BADGE_MAP: Record<string, BadgeVariant> = {
  Supported: {
    className: "bg-emerald-50 text-emerald-700 border-emerald-200",
    label: "Supported",
    icon: CheckCircle2,
  },
  CONSISTENT: {
    className: "bg-emerald-50 text-emerald-700 border-emerald-200",
    label: "Consistent",
    icon: CheckCircle2,
  },
  Contradicted: {
    className: "bg-red-50 text-red-700 border-red-200",
    label: "Contradicted",
    icon: XCircle,
  },
  CONFLICTING: {
    className: "bg-red-50 text-red-700 border-red-200",
    label: "Conflicting",
    icon: AlertTriangle,
  },
  Unverified: {
    className: "bg-amber-50 text-amber-800 border-amber-200",
    label: "Unverified",
    icon: HelpCircle,
  },
  INCOMPLETE: {
    className: "bg-amber-50 text-amber-800 border-amber-200",
    label: "Incomplete",
    icon: Info,
  },
  SINGLE_SOURCE: {
    className: "bg-sky-50 text-sky-800 border-sky-200",
    label: "Single Source",
    icon: Info,
  },
  DIFFERENT_VARIANT: {
    className: "bg-blue-50 text-blue-700 border-blue-200",
    label: "Different Variant",
    icon: Layers,
  },
  MISSING: {
    className: "bg-slate-100 text-slate-700 border-slate-300",
    label: "Missing",
    icon: MinusCircle,
  },
  Recent: {
    className: "bg-emerald-50 text-emerald-700 border-emerald-200",
    label: "Recent",
    icon: Clock,
  },
  Outdated: {
    className: "bg-orange-50 text-orange-800 border-orange-200",
    label: "Outdated",
    icon: Clock,
  },
  "Unknown date": {
    className: "bg-slate-100 text-slate-600 border-slate-300",
    label: "Unknown date",
    icon: HelpCircle,
  },
  complete: {
    className: "bg-emerald-50 text-emerald-700 border-emerald-200",
    label: "Complete",
    icon: CheckCircle2,
  },
  failed: {
    className: "bg-red-50 text-red-700 border-red-200",
    label: "Failed",
    icon: XCircle,
  },
  queued: {
    className: "bg-slate-100 text-slate-700 border-slate-300",
    label: "Queued",
    icon: Clock,
  },
  collecting: {
    className: "bg-blue-50 text-blue-700 border-blue-200",
    label: "Collecting",
    icon: Clock,
  },
  extracting: {
    className: "bg-blue-50 text-blue-700 border-blue-200",
    label: "Extracting",
    icon: Clock,
  },
  verifying: {
    className: "bg-indigo-50 text-indigo-700 border-indigo-200",
    label: "Verifying",
    icon: ShieldCheck,
  },
};

export function StatusBadge({ status }: { status: string }) {
  const cfg = BADGE_MAP[status] ?? {
    className: "bg-slate-100 text-slate-700 border-slate-300",
    label: status,
    icon: Info,
  };
  const Icon = cfg.icon;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${cfg.className}`}
    >
      <Icon className="h-3 w-3 shrink-0" />
      <span>{cfg.label}</span>
    </span>
  );
}

export function SampleBadge() {
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800 whitespace-nowrap">
      Sample data
    </span>
  );
}

export function ModeBadge({ mode }: { mode?: "gemini" | "local_demo" | string }) {
  if (mode === "gemini") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700 whitespace-nowrap">
        <ShieldCheck className="h-3 w-3" />
        Gemini + Python rules
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 whitespace-nowrap">
      Local demo mode
    </span>
  );
}
