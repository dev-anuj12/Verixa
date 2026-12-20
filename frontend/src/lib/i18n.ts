export type VerixaLocale = "en" | "hi" | "mr";

export const LOCALE_LABELS: Record<VerixaLocale, string> = {
  en: "English",
  hi: "हिंदी",
  mr: "मराठी",
};

const STORAGE_KEY = "verixa_locale";

export function getStoredLocale(): VerixaLocale {
  if (typeof window === "undefined") return "en";
  const val = window.localStorage.getItem(STORAGE_KEY);
  if (val === "hi" || val === "mr" || val === "en") return val;
  return "en";
}

export function setStoredLocale(locale: VerixaLocale): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEY, locale);
  window.dispatchEvent(new Event("verixa-locale-changed"));
}

export function formatINR(amount?: number | null): string {
  if (amount == null || Number.isNaN(amount)) return "Not available";
  return `₹${Math.round(amount).toLocaleString("en-IN")}`;
}

export const UI_COPY: Record<
  VerixaLocale,
  {
    heroTitlePrefix: string;
    heroTitleAccent: string;
    heroSubtitle: string;
    exploreCta: string;
    verifyCta: string;
    statusHelp: Record<string, string>;
  }
> = {
  en: {
    heroTitlePrefix: "Verify Before",
    heroTitleAccent: "You Buy.",
    heroSubtitle:
      "Make confident purchasing decisions with evidence-backed product verification, intelligent comparison and transparent product information.",
    exploreCta: "Explore Products",
    verifyCta: "Verify a Product",
    statusHelp: {
      Supported: "Confirmed by a reliable manufacturer specification, standard, or direct evidence snippet.",
      Contradicted: "Directly disagrees with reliable evidence found in another source.",
      Unverified: "We could not find reliable evidence to confirm this claim. Check with the manufacturer before purchasing.",
      CONFLICTING: "Two or more sources state different values for the same product variant.",
      MISSING: "This specification was not mentioned in the available sources (missing is not contradicted).",
    },
  },
  hi: {
    heroTitlePrefix: "खरीदने से पहले।",
    heroTitleAccent: "जो दिखता है उसे प्रमाण से जांचें।",
    heroSubtitle:
      "खरीदारी से पहले उत्पादों की तुलना करें, भ्रामक दावों को पहचानें और प्रमाण के साथ उत्पाद की जानकारी सत्यापित करें।",
    exploreCta: "उत्पाद खोजें",
    verifyCta: "उत्पाद सत्यापित करें",
    statusHelp: {
      Supported: "निर्माता के दस्तावेज़ या विश्वसनीय प्रमाण से इसकी पुष्टि हुई है।",
      Contradicted: "यह जानकारी किसी अन्य विश्वसनीय स्रोत के प्रमाण से सीधे मेल नहीं खाती।",
      Unverified: "इस दावे की पुष्टि के लिए पर्याप्त प्रमाण नहीं मिला। खरीदने से पहले निर्माता से जांच करें।",
      CONFLICTING: "एक ही मॉडल के लिए अलग-अलग स्रोतों में अलग जानकारी दी गई है।",
      MISSING: "उपलब्ध दस्तावेज़ों में यह जानकारी नहीं मिली (अनुपलब्ध जानकारी को गलत नहीं माना जाता)।",
    },
  },
  mr: {
    heroTitlePrefix: "खरेदी करण्यापूर्वी.",
    heroTitleAccent: "दाव्यांची पुराव्यासह खात्री करा.",
    heroSubtitle:
      "खरेदीपूर्वी उत्पादनांची तुलना करा, दिशाभूल करणारे दावे ओळखा आणि पुराव्यासह उत्पादनाची माहिती तपासा.",
    exploreCta: "उत्पादने शोधा",
    verifyCta: "उत्पादन तपासा",
    statusHelp: {
      Supported: "उत्पादकाच्या अधिकृत माहितीवरून किंवा विश्वसनीय पुराव्यावरून याची पुष्टी झाली आहे.",
      Contradicted: "ही माहिती दुसऱ्या विश्वसनीय स्रोतातील पुराव्याशी थेट विसंगत आहे.",
      Unverified: "या दाव्याची पुष्टी करण्यासाठी पुरेसा पुरावा सापडला नाही. खरेदीपूर्वी उत्पादकाकडे तपासा.",
      CONFLICTING: "एकाच मॉडेलसाठी वेगवेगळ्या स्रोतांमध्ये वेगळी माहिती दिली आहे.",
      MISSING: "उपलब्ध स्रोतांमध्ये ही माहिती नमूद केलेली नाही (नसलेली माहिती खोटी मानली जात नाही).",
    },
  },
};
