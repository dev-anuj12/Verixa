import type { Metadata } from "next";
import Link from "next/link";
import { LandingNav } from "@/components/landing/LandingNav";
import { LandingFooter } from "@/components/landing/LandingFooter";
import { LEGAL_REVIEW_NOTE, PRIVACY_SECTIONS } from "@/content/legal";

export const metadata: Metadata = {
  title: "Privacy Policy — VERIXA",
  description: "How VERIXA handles accounts, uploaded files, URLs, and optional Gemini AI processing.",
};

export default function PrivacyPage() {
  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <LandingNav forceSolid />
      <main id="main-content" className="flex-1 pt-28 pb-20 px-4 sm:px-6 lg:px-8">
        <article className="mx-auto max-w-3xl rounded-2xl border border-slate-200 bg-white p-8 sm:p-10 shadow-sm space-y-8">
          <header className="space-y-3 border-b border-slate-100 pb-6">
            <div className="inline-flex items-center rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800">
              {LEGAL_REVIEW_NOTE}
            </div>
            <h1 className="font-display text-3xl sm:text-4xl font-bold text-navy-900 tracking-tight">
              Privacy Policy
            </h1>
            <p className="text-sm text-slate-500">
              Plain-language summary of what VERIXA actually collects and stores.
            </p>
          </header>

          <div className="space-y-6">
            {PRIVACY_SECTIONS.map((s) => (
              <section key={s.heading} className="space-y-2">
                <h2 className="font-display text-lg font-bold text-navy-900">{s.heading}</h2>
                <p className="text-sm text-slate-600 leading-relaxed">{s.body}</p>
              </section>
            ))}
          </div>

          <div className="pt-4 border-t border-slate-100 text-sm">
            <Link href="/" className="font-medium text-accent-600 hover:underline">
              &larr; Back to VERIXA home
            </Link>
          </div>
        </article>
      </main>
      <LandingFooter />
    </div>
  );
}
