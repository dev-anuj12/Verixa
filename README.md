# VERIXA — Verify Before You Buy

**VERIXA** is a local, evidence-based product information verifier that cross-checks specifications, claims, source reliability, and document freshness across multiple sources (PDF, DOCX, TXT, manual text, and safely fetched URLs).

Every finding stores its **source, page/URL, and verbatim evidence snippet** verified directly against source text. Deterministic Python engines compute all verification statuses; Gemini (`google-genai`) is optional and used strictly for structured extraction, semantic matching (guarded by verbatim snippet checks), and plain-language summaries.

> Works cleanly **with or without a Gemini API key**. When `GEMINI_API_KEY` is unset (or if the API fails), VERIXA automatically runs in **Local demo mode** using a rule-based extractor with the exact same schema.

---

## Features

- **Strict Evidence Guard:** Any extracted field, claim, or date whose snippet cannot be matched verbatim inside the source text is automatically dropped.
- **Conflict & Variant Detection:** Normalizes units (`GB`/`TB`, `months`/`years`, `hours`, currency). Groups by model/variant so distinct model numbers are reported as `DIFFERENT_VARIANT` instead of `CONFLICTING`.
- **Missing Info ≠ Contradicted:** Config-driven required fields per category (`laptop`, `smartphone`, `other`). Absent values show `"Not available"`.
- **Claim Verification:** Rules-first (`Supported`, `Contradicted`, `Unverified`). Nothing is `Supported` without authoritative/measurable evidence.
- **Rule-Based Source Reliability & Freshness:** Classifies sources (`Manufacturer`, `Certification body`, `Seller`, `User text`, `Unknown`) with explicit factors, plus configurable freshness threshold (default `365` days; undated sources are `Unknown date`, never `Outdated`).
- **Safe URL Fetcher:** `httpx` + BeautifulSoup with 10s timeout, 2 MB cap, redirect checks, and private/loopback/link-local IP blocking (SSRF protection).
- **PDF Reports:** Exportable ReportLab PDF reports covering specs, conflicts, missing fields, claims, source reliability, verbatim evidence references, consumer guidance, and `"Sample data"` labels.
- **Seeded Offline Demo:** Real generated PDF/DOCX/TXT files in `backend/sample_data/` for **Aero 14** (`AX14-2025`) and **Zenith Pro 15** (`ZP15-2025`), run through the actual verification pipeline via `POST /api/samples/load`.

---

## Project Layout

```text
Verixa/
├── backend/
│   ├── app/
│   │   ├── engines/         # extraction, evidence_guard, normalization, conflicts,
│   │   │                    # missing_info, claims, reliability, freshness, explanation, comparison
│   │   ├── services/        # file_parser, url_fetcher, pipeline, pdf_report, sample_generator
│   │   ├── config.py        # Pydantic Settings + category required fields
│   │   ├── database.py      # SQLAlchemy 2.0 (SQLite default, PostgreSQL via DATABASE_URL)
│   │   ├── models.py        # Products, Sources, Specifications, Claims, Evidence,
│   │   │                    # VerificationResults, Comparisons, AnalysisHistory, AppSettings
│   │   ├── schemas.py       # Pydantic v2 request/response contracts
│   │   ├── routes.py        # All /api/* endpoints
│   │   └── main.py          # FastAPI app, CORS, error handling
│   ├── sample_data/         # Generated real PDF/DOCX/TXT sample files
│   ├── tests/               # pytest unit & end-to-end integration tests
│   └── requirements.txt
├── frontend/                # Next.js (App Router) + React + TypeScript + Tailwind + Recharts
├── docs/
│   └── DECISIONS.md         # Architectural choices & assumptions
└── .env.example
```

---

## Quick Start

### 1. Configure Environment (optional)
Copy `.env.example` to `.env` in the repo root (and/or `frontend/.env.local`). Leaving `GEMINI_API_KEY` blank enables **Local demo mode** automatically.

To enable Gemini (backend only):
```env
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

To use PostgreSQL instead of SQLite:
```env
DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/verixa
```

---

### 2. Run Backend

#### Windows (PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.services.sample_generator
uvicorn app.main:app --reload --port 8000
```

#### macOS / Linux
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.services.sample_generator
uvicorn app.main:app --reload --port 8000
```

API health check: `http://localhost:8000/api/health`  
Interactive OpenAPI docs: `http://localhost:8000/docs`

---

### 3. Run Frontend

Open a second terminal:

#### Windows / macOS / Linux
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` in your browser.

---

## Running Tests

#### Windows (PowerShell)
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

#### macOS / Linux
```bash
cd backend
.venv/bin/pytest -v
```

Frontend production build check:
```bash
cd frontend
npm run build
```

---

## Seeded Demo Verification (`Aero 14` & `Zenith Pro 15`)

Click **Load & Verify Sample Products** on `/verify` (or **Load Sample Demo Data** on `/dashboard`) to run the real pipeline on:

- **Aero 14 (`AX14-2025`)**
  - RAM: `16 GB` (Manufacturer PDF A) vs `8 GB` (Seller DOCX B) → **CONFLICTING**
  - Storage: `512 GB` across all 3 sources → **CONSISTENT**
  - Warranty: `1 year` only in A → **INCOMPLETE**
  - Operating System: omitted → **MISSING** (`Not available` in Compare)
  - `"20-hour battery"` claim vs A's `9 hours` → **Contradicted**
  - `"military-grade"` with no MIL-STD reference → **Unverified**
  - `"IP-rated splash resistant"` with A's `IP53` / `IEC 60529` cert line → **Supported**
  - Source dates: `2026-10-15` (**Recent**), `2023-04-10` (**Outdated**), omitted (**Unknown date**)
- **Zenith Pro 15 (`ZP15-2025`)**: Complete, conflict-free workstation laptop (`32 GB` RAM, `1 TB` / `1024 GB` SSD, `14 hours` battery, `Windows 11 Pro`) for meaningful side-by-side comparison.

---

## 3-Minute Judge Demo Script (VERIXA v2)

1. **Sign In (10s):** Open `http://localhost:3000/login` and click **Continue as Seeded Demo User** (`demo@verixa.local` — or click the quick button in the top banner on any page).
2. **Load Real Sample Pipeline (20s):** Open `/verify` and click **Load & Verify Sample Products**. This executes the real orchestrator pipeline on generated PDF/DOCX/TXT/CSV files (Aero 14 v1 + EU regional variant + return policy + Aero 14 Snapshot #2 + 36 customer reviews + Zenith Pro 15).
3. **Product Identity Check (25s):** On Aero 14's results page, click the **Identity** tab. Show `aero_14_D_eu_regional_variant.txt` (`SKU: AX14-2025-EU`, `32 GB RAM`) flagged **`VARIANT_MISMATCH`** and **Excluded from conflicts**.
4. **Conflict List Stays Clean (20s):** Click **Conflicts** — RAM conflict is strictly `16 GB` (Manufacturer PDF) vs `8 GB` (Seller DOCX). The EU variant's `32 GB` is never mixed in!
5. **Promise Ledger Diff (25s):** Click **Ledger** — compare Snapshot `#1` vs Snapshot `#2` and show the warranty change (`1 year` → `2 years`) with **both verbatim quotes**.
6. **Hidden Purchase Conditions (20s):** Click **Conditions** — show the `15% restocking fee`, `non-returnable items`, carry-in warranty exclusion, and third-party seller terms presented neutrally as *"Condition to be aware of"*.
7. **Contradiction Network Click-Through (20s):** Click **Network** — click a source or claim node in the interactive React Flow graph to inspect its verbatim snippet, then toggle **Accessible List**.
8. **Limitations & BIS Certifications (25s):** Click **Limitations & Certs** — highlight transparent coverage counts separated from claim truth, plus `R-41098234` honestly labeled **`UNABLE_TO_VERIFY`** (no open public BIS API). Open **Paste / Match Official Record**, enter `R-41098234` / `AeroTech` / `AX14-2025` / `2028-10-15`, and click **Verify Against Listing** → **`VERIFIED`**.
9. **Customer Complaints (15s):** Click **Complaints** — show recurring `battery` and `overheating` mentions grouped across the 36 sample reviews, labelled **`customer-reported`**.
10. **Vault & PDF Report (20s):** Click **Download PDF**, then open **Evidence Vault** (`/vault`) in the sidebar to see the auto-saved snapshots and PDF report with SHA-256 hashes.

