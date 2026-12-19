// Typed, single-source-of-truth DEMO DATA for the public landing page interactive preview.
// Clearly labelled DEMO DATA in the UI. Edit this file to update interactive showcase copy.

export interface DemoQuote {
  id: string;
  sourceName: string;
  sourceType: "Seller Listing" | "Manufacturer Datasheet" | "Regional Datasheet";
  snippet: string;
  location: string;
  badge: string;
}

export interface DemoScenario {
  id: "battery-conflict" | "regional-variant";
  tabLabel: string;
  productName: string;
  model: string;
  verdictLabel: string;
  verdictTone: "contradicted" | "variant";
  headline: string;
  summary: string;
  quotes: DemoQuote[];
  explanation: string;
}

export const LANDING_DEMO_SCENARIOS: DemoScenario[] = [
  {
    id: "battery-conflict",
    tabLabel: "Claim Contradiction",
    productName: "Aero 14 Ultrabook",
    model: "AX14-2025",
    verdictLabel: "Contradicted: needs attention",
    verdictTone: "contradicted",
    headline: 'Seller claim "20-hour battery life" vs manufacturer sheet',
    summary:
      "A third-party listing advertises 20 hours, directly exceeding the manufacturer datasheet figure for the same model.",
    quotes: [
      {
        id: "seller-battery",
        sourceName: "MegaDealz Seller Brochure (DOCX)",
        sourceType: "Seller Listing",
        snippet:
          "Experience the sleek Aero 14 with up to 20-hour battery life for nonstop productivity.",
        location: "Page 1 · Marketing paragraph",
        badge: "Claimed",
      },
      {
        id: "mfg-battery",
        sourceName: "AeroTech Official Datasheet (PDF)",
        sourceType: "Manufacturer Datasheet",
        snippet: "Battery: up to 9 hours (video playback)",
        location: "Page 1 · Power specification",
        badge: "Authoritative spec",
      },
    ],
    explanation:
      "Deterministic rule check compares normalized hours for the matching AX14-2025 variant. Because 20h exceeds the manufacturer's 9h figure, the claim is marked Contradicted — both verbatim snippets remain attached.",
  },
  {
    id: "regional-variant",
    tabLabel: "Regional Variant",
    productName: "Aero 14 Ultrabook",
    model: "AX14-2025 vs AX14-2025-EU",
    verdictLabel: "Variant mismatch: excluded from comparison, not deceptive",
    verdictTone: "variant",
    headline: "Regional SKU suffix differs from the target listing",
    summary:
      "A European datasheet lists 32 GB RAM under SKU AX14-2025-EU. VERIXA flags it as a separate variant instead of raising a false spec conflict.",
    quotes: [
      {
        id: "target-sku",
        sourceName: "AeroTech Official Datasheet (PDF)",
        sourceType: "Manufacturer Datasheet",
        snippet: "Model Number: AX14-2025 · RAM: 16 GB LPDDR5",
        location: "Page 1 · Target identity",
        badge: "Target variant",
      },
      {
        id: "eu-sku",
        sourceName: "EU Regional Spec Sheet (TXT)",
        sourceType: "Regional Datasheet",
        snippet: "Model Number: AX14-2025-EU · Region: EU · RAM: 32 GB LPDDR5X",
        location: "Body · Regional SKU",
        badge: "Excluded variant",
      },
    ],
    explanation:
      "Different model/region suffixes are treated as distinct products. Excluding AX14-2025-EU keeps the conflict report honest and prevents calling legitimate regional configurations deceptive.",
  },
];
