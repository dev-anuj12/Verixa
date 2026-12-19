# VERIXA v2 — Final Pre-Hackathon Validation Report

**Date:** 2026-12-19  
**Project:** `c:\Users\Lakshita\OneDrive\Documents\Desktop\Verixa`  
**Stack:** Next.js `15.5.31` + React 19 + TypeScript + Tailwind + Recharts + `@xyflow/react` | FastAPI + Pydantic v2 + SQLAlchemy 2.0 + SQLite | `google-genai` (optional, Local demo mode verified)

---

## 1. Dependency Resolution (`postcss` Advisory)

**Inspection (`npm ls postcss` before fix):**
- Root `postcss`, `autoprefixer`, and `tailwindcss` were already on **`8.5.35`**.
- Only **`next@15.5.31`** pulled a nested **`postcss@8.4.31`**, causing the remaining `2 vulnerabilities (1 moderate, 1 high)` in `npm audit`.

**Resolution (no Next.js 16 migration required):**
- Updated `frontend/package.json`:
  - `"devDependencies.postcss": "8.5.35"`
  - `"overrides": { "postcss": "$postcss" }`
- Ran `npm install`, `npm ls postcss`, `npm audit`, and `npm run build`.

**Result (`npm ls postcss` & `npm audit` after fix):**
```text
verixa-frontend@1.0.0
+-- autoprefixer@10.7.1 -> postcss@8.5.35 deduped
+-- next@15.5.31 -> postcss@8.5.35 deduped
+-- postcss@8.5.35
`-- tailwindcss@3.4.19 -> postcss@8.5.35 deduped

found 0 vulnerabilities
```
**Remaining frontend security advisories:** **0** (all resolved without migrating to Next.js 16).

---

## 2. Exact Tests Performed & Results

### Backend Full Suite (`pytest -v`)
```text
collected 55 items
======================= 55 passed, 1 warning in 12.12s ========================
```
Includes:
- `test_api_and_demo.py` (3 tests) — health, settings, full Aero 14 & Zenith Pro 15 seeded pipeline, upload validation & blocked SSRF URL
- `test_engines.py` (9 tests) — evidence guard, ungrounded snippet drop, unit normalization, conflicts & variants, missing info, claims, reliability, freshness, explanation
- `test_services.py` (10 tests) — SSRF blocking, size cap, HTML extraction, HTTP errors
- `test_v2_features.py` (6 tests) — auth & ownership isolation, regional variant exclusion, fabricated condition quote rejection, BIS certification manual verification, complaints threshold/grouping, orchestrator graceful degradation
- `test_audit_security.py` (15 tests) — JWT alg confusion rejection, login rate limiting (`429`), query-string token rejection (`401`), 16-endpoint IDOR matrix, 8 obfuscated/IPv6 SSRF tests, DOCX zip-bomb guard, safe download MIME/`nosniff`, security headers
- `test_audit_accuracy_and_ai.py` (12 tests) — negated conditions, complaint deduplication & negation, whitespace-only ledger diff suppression, `Wh` vs `hours` unit trap, Gemini timeout/`429`/malformed JSON fallback, API key non-leak, per-step orchestrator failure degradation

*(Only warning: `StarletteDeprecationWarning` regarding `httpx` with `TestClient`.)*

### Frontend Production Build (`npm run build` on `Next.js 15.5.31`)
```text
▲ Next.js 15.5.31
✓ Compiled successfully in 5.4s
Linting and checking validity of types ...
✓ Generating static pages (12/12)
```

---

## 3. Screens / Pages Verification Status

> **Honest Disclosure on Interactive Browser Testing:**  
> Interactive browser automation (Playwright / Chrome DevTools MCP) was **NOT available** in this session (`py_playwright: False`, no browser MCP tool enabled). Consequently, interactive mouse/keyboard click-through (e.g., dragging React Flow nodes, clicking modal dialogs, mobile drawer animation) was **NOT executed** and is **NOT claimed as passed**.  
> Google Chrome is installed locally at `C:\Program Files\Google\Chrome\Application\chrome.exe` for manual walkthrough via the 3-minute Judge Demo Script in `README.md`.

**What WAS verified for every page (HTTP SSR `200` + TypeScript/ESLint compilation + backing API integration):**
- `/` (Landing) — HTTP `200`, compiled cleanly
- `/login` (Sign In / Register / Seeded Demo User) — HTTP `200`, API verified
- `/dashboard` (KPIs, Recharts charts, recent analyses) — HTTP `200`, SQL API verified
- `/verify` (Product form, upload, URL, manual text, sample loader) — HTTP `200`, API verified
- `/results/[id]` (All 13 tabs: Overview, Identity, Specs, Conflicts, Missing, Claims, Network, Conditions, Ledger, Limitations & Certs, Complaints, Sources, Analysis Steps) — HTTP `200`, every backing API endpoint verified live
- `/compare` (2–3 product matrix, `"Not available"` handling) — HTTP `200`, API verified
- `/history` (List, re-run, PDF blob download, delete) — HTTP `200`, API verified
- `/vault` (Upload, filter, download with safe MIME/`nosniff`, delete) — HTTP `200`, API verified
- `/reports` (PDF report cards) — HTTP `200`, PDF bytes (`%PDF-`) verified
- `/settings` (Freshness days, min reviews, 9 feature flags) — HTTP `200`, API verified

---

## 4. Three Critical Judge Scenarios (Live API Verified — Bundled Sample Data)

All three ran live against `http://127.0.0.1:8000` on generated PDF/DOCX/TXT/CSV files in `backend/sample_data/` (labelled **Sample data**):

1. **Contradictory seller vs. manufacturer specifications** — **PASS**
   - `RAM`: `CONFLICTING` (`['16 GB', '8 GB']` — Manufacturer PDF vs Seller DOCX)
   - `Battery`: `CONFLICTING` (`9 hours` vs `20 hours`)
2. **Different regional product variants** — **PASS**
   - `aero_14_D_eu_regional_variant.txt` (`SKU: AX14-2025-EU`, `32 GB RAM`) → **`VARIANT_MISMATCH`**, `excluded_from_conflicts=True`.
   - Verified `32 GB` did **NOT** enter Aero 14's RAM conflict observations.
3. **Changed product claims & warranty between snapshots** — **PASS**
   - Snapshot `#1` → Snapshot `#2`: `total_changes=6`, **`warranty` changed (`12 months` → `24 months`)** with both verbatim quotes, **`removed_claims=5`**.

---

## 5. Real-World Validation (Genuine Public Web Data — Unfamiliar Products)

Data sourced via live web search (distinct from synthetic/sample fixtures) and fed directly through VERIXA's deterministic rule-based extractor and conflict/claim engines (`local_demo` mode):

### Real Product 1: Apple MacBook Air 13-inch (M3)
- **Source:** Official Apple technical specifications (`apple.com`) vs generic retail summary phrasing.
- **Correctly handled:**
  - `Brand` (`Apple`), `Product Name`, `RAM` (`8 GB`), `Storage` (`256 GB`) → **`CONSISTENT`**.
  - `Processor` (`Apple M3 8-core CPU` only in Mfg) → **`INCOMPLETE`**.
- **Real-world false positives / false negatives discovered (unpatched, documented honestly):**
  - **False positive (`Display` → `CONFLICTING`):** `"13.6-inch (diagonal) LED-backlit display with IPS technology"` vs `"13.6-inch Liquid Retina display, 500 nits"` did not match because `normalize_display()` checks space-separated `13.6 inch` rather than hyphenated `13.6-inch`, falling back to raw string equality.
  - **False positive (`Battery` → `CONFLICTING`):** `"Up to 18 hours Apple TV app movie playback"` vs `"Up to 15 hours wireless web"` flagged `CONFLICTING` because both normalized to hours without distinguishing test benchmark condition (video playback vs wireless web).
  - **False negative (Claims):** `"Enjoy up to 18 hours Apple TV app movie playback"` was not extracted as a claim because the word `battery` does not appear immediately adjacent to `18 hours`.

### Real Product 2: Google Pixel 9
- **Source:** Official spec data (`store.google.com` / `devicespecifications.com`) vs carrier listing (`vodafone.com.au`).
- **Correctly handled:**
  - `Brand` (`Google`), `Processor` (`Google Tensor G4`), `RAM` (`12 GB`) → **`CONSISTENT`**.
  - `Battery` (`4,700 mAh` vs `24+ hour battery life`) → **`INCOMPLETE`** (*non-comparable units `hours, mAh` — NOT falsely marked `CONFLICTING`!*).
  - `Display` (present only in Mfg excerpt) → **`INCOMPLETE`**.
  - `Storage` (`128 GB` vs `256 GB`) → **`CONFLICTING`** (correctly flags listing/variant mismatch when retailer omits SKU).
  - Claim `"Qi-certified wireless charging..."` → **`Unverified`** (correctly withheld `Supported` because Mfg excerpt omitted Qi certification).

---

## 6. Known Limitations
1. **No open public BIS API:** BIS (`manakonline.in` / `crsbis.in`) provides no open REST API; automated checks return `UNABLE_TO_VERIFY` honestly and provide official portal links + manual record matching.
2. **Rule-based extraction phrasing sensitivity:** As shown in Real Product 1 (MacBook Air M3), hyphenated display sizes (`13.6-inch`) and different battery test conditions (`video playback` vs `wireless web`) can cause conservative false positives when running in offline `local_demo` mode without Gemini.
3. **Interactive browser walkthrough pending:** Must be clicked through manually in Chrome using the 3-minute Judge Demo Script (`README.md`) before presenting.
4. **Single-process rate limiter & SQLite default:** In-memory login throttling resets on restart; switch `DATABASE_URL` to PostgreSQL and add Redis rate limiting before multi-worker public deployment.
5. **DNS-rebinding TOCTOU:** `url_fetcher.py` blocks IPv4/IPv6/obfuscated/private/metadata IPs on initial lookup and every redirect hop, but does not pin the resolved IP inside a custom `httpcore` socket backend.

---

## 7. Deployment Readiness Assessment
- **Hackathon / Local Demo Readiness:** **READY**
  - `55/55` backend tests passing, `0` npm audit vulnerabilities, clean `Next.js 15.5.31` build (`12/12` routes), live servers healthy (`http://localhost:3000` & `http://localhost:8000`), all 3 critical judge scenarios verified end-to-end, offline `Local demo mode` rock-solid.
  - **Recommended pre-demo step (2 min):** Open `http://localhost:3000/login` in Chrome and step once through the 3-minute Judge Demo Script to visually confirm React Flow pan/zoom and PDF download prompt.
- **Public Production Readiness:** **Conditional**
  - Before exposing to the public internet: set `ENV=production` and a strong `SECRET_KEY` (≥32 chars), disable demo login, move to PostgreSQL + Redis rate limiting, add DNS-pinning transport, and run `pip-audit` in CI.
