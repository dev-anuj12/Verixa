import type { Metadata } from "next";
import { Inter, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const display = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-display",
  weight: ["600", "700", "800"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "VERIXA — Before You Buy. Verify What You Believe.",
  description:
    "Uncover misleading claims, conflicting specifications and hidden purchase conditions with evidence-driven product verification.",
  openGraph: {
    title: "VERIXA — Before You Buy. Verify What You Believe.",
    description:
      "Evidence-driven product verification for online listings, datasheets, warranties, and specifications.",
    type: "website",
    siteName: "VERIXA",
  },
  twitter: {
    card: "summary_large_image",
    title: "VERIXA — Verify Before You Buy",
    description:
      "Evidence-based verification for online product listings. Every finding backed by source, page, and verbatim snippet.",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={`${inter.variable} ${display.variable} scroll-smooth`}>
      <body className="font-sans antialiased text-navy-900 bg-slate-50 overflow-x-hidden">
        {children}
      </body>
    </html>
  );
}
