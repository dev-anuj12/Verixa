import React from "react";
import Link from "next/link";
import { BrandLogo } from "./BrandLogo";

export function LandingFooter() {
  const year = new Date().getFullYear();
  return (
    <footer className="bg-navy-950 text-slate-300 border-t border-white/10">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-14">
        <div className="grid gap-10 md:grid-cols-12">
          <div className="md:col-span-5 space-y-4">
            <BrandLogo theme="dark" showTagline />
            <p className="text-sm text-slate-400 max-w-sm leading-relaxed">
              Evidence-based product information verification. Every finding links back to a
              source, location, and verbatim snippet — never guesses or hidden scores.
            </p>
          </div>

          <div className="md:col-span-3 space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Platform
            </h3>
            <ul className="space-y-2.5 text-sm">
              <li><Link href="/#about" className="hover:text-white transition">About</Link></li>
              <li><Link href="/#features" className="hover:text-white transition">Features</Link></li>
              <li><Link href="/#how-it-works" className="hover:text-white transition">How It Works</Link></li>
              <li><Link href="/login" className="hover:text-white transition">Login</Link></li>
            </ul>
          </div>

          <div className="md:col-span-4 space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Legal &amp; Contact
            </h3>
            <ul className="space-y-2.5 text-sm">
              <li><Link href="/contact" className="hover:text-white transition">Contact</Link></li>
              <li><Link href="/privacy" className="hover:text-white transition">Privacy Policy</Link></li>
              <li><Link href="/terms" className="hover:text-white transition">Terms &amp; Conditions</Link></li>
            </ul>
          </div>
        </div>

        <div className="mt-12 pt-6 border-t border-white/10 flex flex-wrap items-center justify-between gap-4 text-xs text-slate-400">
          <p>&copy; {year} VERIXA. All rights reserved.</p>
          <p>Evidence first. Transparency always.</p>
        </div>
      </div>
    </footer>
  );
}
