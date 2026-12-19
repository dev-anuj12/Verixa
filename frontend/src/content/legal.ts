// Editable legal content for /privacy and /terms.
// Reflects ONLY what VERIXA actually does today — no invented jurisdictions,
// compliance certifications, or retention promises.

export const LEGAL_REVIEW_NOTE =
  "Template for review. Update before production use.";

export const PRIVACY_SECTIONS = [
  {
    heading: "1. Accounts and Authentication",
    body: "When you create an account or sign in, VERIXA stores your email address, display name, and a salted password hash (PBKDF2-HMAC-SHA256). Access tokens are stored in your browser's local storage and sent as Bearer headers to authorize access to your own analyses and vault items.",
  },
  {
    heading: "2. Uploaded Files, URLs, and Stored Evidence",
    body: "Documents you upload (PDF, DOCX, TXT, CSV, JSON, PNG, JPG), text you paste, and product URLs you submit are processed by the backend to extract specifications, claims, purchase conditions, and verbatim evidence snippets. Original files, snapshots, and generated PDF reports are stored scoped to your user account so you can view, download, or delete them.",
  },
  {
    heading: "3. Third-Party AI Processing (Optional)",
    body: "When the backend is configured with a GEMINI_API_KEY, excerpts from submitted documents and reviews may be sent to Google's Gemini API for structured extraction, clause identification, review tagging, and plain-language summaries. When no key is configured, VERIXA runs locally in deterministic Local demo mode without calling an external AI provider.",
  },
  {
    heading: "4. External URL Fetching",
    body: "If you submit a product URL, the backend fetches that public HTTP/HTTPS page directly while blocking private, loopback, and metadata IP addresses, and enforcing timeout and byte-size caps. Failed fetches are recorded as limitations and excluded from verification.",
  },
  {
    heading: "5. Deleting Your Data",
    body: "You can delete individual analyses from Analysis History and individual files from the Evidence Vault. Deleting an analysis cascades to its extracted specifications, claims, evidence records, and verification results.",
  },
];

export const TERMS_SECTIONS = [
  {
    heading: "1. Purpose of VERIXA",
    body: "VERIXA is an evidence-oriented product information verification tool. It organizes extracted specifications, claims, purchase conditions, and customer-reported feedback from sources you provide or fetch.",
  },
  {
    heading: "2. No Legal, Financial, or Warranty Guarantee",
    body: "Outputs reflect only what is present in the available sources at the time of analysis. VERIXA does not guarantee completeness, accuracy, merchantability, or fitness for a particular purpose, and does not provide legal advice or formal certification determinations.",
  },
  {
    heading: "3. Honest Status Definitions",
    body: "Missing evidence is reported as missing or 'Not available' — never as proof of deception. When an external lookup (such as BIS/ISI/CRS certification portals) cannot be accessed programmatically, VERIXA reports 'Unable to verify' and links to official public portals for manual review. Customer review summaries are labelled 'customer-reported' and are not verified facts.",
  },
  {
    heading: "4. Acceptable Use",
    body: "Only upload documents, URLs, and review datasets that you are permitted to access and process. Do not attempt to submit malicious payloads, bypass access controls, or scrape protected third-party services through VERIXA.",
  },
  {
    heading: "5. Third-Party Services",
    body: "Optional Gemini AI processing and external public websites referenced by URL remain subject to their respective providers' terms of service.",
  },
];
