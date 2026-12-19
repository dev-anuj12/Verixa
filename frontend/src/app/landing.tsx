import React from "react";
import dynamic from "next/dynamic";
import { LandingNav } from "@/components/landing/LandingNav";
import { HeroSection } from "@/components/landing/HeroSection";
import { ProblemSection } from "@/components/landing/ProblemSection";
import { LandingFooter } from "@/components/landing/LandingFooter";

const SolutionSection = dynamic(
  () => import("@/components/landing/SolutionSection").then((m) => m.SolutionSection),
  { ssr: true }
);
const InteractiveDemo = dynamic(
  () => import("@/components/landing/InteractiveDemo").then((m) => m.InteractiveDemo),
  { ssr: true }
);
const HowItWorksSection = dynamic(
  () => import("@/components/landing/HowItWorksSection").then((m) => m.HowItWorksSection),
  { ssr: true }
);
const WhyAndAboutSection = dynamic(
  () => import("@/components/landing/WhyAndAboutSection").then((m) => m.WhyAndAboutSection),
  { ssr: true }
);

export default function LandingPage() {
  return (
    <div className="min-h-screen flex flex-col bg-white text-navy-900">
      <LandingNav />
      <main id="main-content" className="flex-1">
        <HeroSection />
        <ProblemSection />
        <SolutionSection />
        <InteractiveDemo />
        <HowItWorksSection />
        <WhyAndAboutSection />
      </main>
      <LandingFooter />
    </div>
  );
}
