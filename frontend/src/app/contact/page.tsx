import type { Metadata } from "next";
import Link from "next/link";
import { Mail } from "lucide-react";
import { LandingNav } from "@/components/landing/LandingNav";
import { LandingFooter } from "@/components/landing/LandingFooter";

export const metadata: Metadata = {
  title: "Contact — VERIXA",
  description: "Contact information for the VERIXA deployment.",
};

export default function ContactPage() {
  const contactEmail = process.env.NEXT_PUBLIC_CONTACT_EMAIL?.trim() || "";

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <LandingNav forceSolid />
      <main id="main-content" className="flex-1 pt-28 pb-20 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl rounded-2xl border border-slate-200 bg-white p-8 sm:p-10 shadow-sm space-y-6">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-accent-50 text-accent-600 border border-accent-100">
            <Mail className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="font-display text-3xl sm:text-4xl font-bold text-navy-900 tracking-tight">
            Contact VERIXA
          </h1>
          {contactEmail ? (
            <div className="space-y-2 text-sm text-slate-600 leading-relaxed">
              <p>For questions about this VERIXA instance, email:</p>
              <a
                href={`mailto:${contactEmail}`}
                className="inline-block text-base font-semibold text-accent-600 hover:underline break-all"
              >
                {contactEmail}
              </a>
            </div>
          ) : (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600 leading-relaxed">
              No public contact email is configured for this local deployment yet. Set{" "}
              <code className="rounded bg-white border border-slate-200 px-1.5 py-0.5 text-xs text-navy-900">
                NEXT_PUBLIC_CONTACT_EMAIL
              </code>{" "}
              in <code className="rounded bg-white border border-slate-200 px-1.5 py-0.5 text-xs text-navy-900">frontend/.env.local</code>{" "}
              to publish a real contact address.
            </div>
          )}
          <div className="pt-4 border-t border-slate-100 text-sm">
            <Link href="/" className="font-medium text-accent-600 hover:underline">
              &larr; Back to VERIXA home
            </Link>
          </div>
        </div>
      </main>
      <LandingFooter />
    </div>
  );
}
