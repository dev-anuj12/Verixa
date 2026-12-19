# VERIXA — Smart Shopping & AI Invoice Intelligence Upgrade Report

## 1. Executive Summary
VERIXA has been extended into an India-first consumer product intelligence platform with three integrated entry points—**Smart Shopping** (`/shopping`), **AI Invoice Upload** (`/verify/invoice`), and **Product URL / Document Verification** (`/verify`)—all wired into the existing VERIXA verification engine, SQLite/PostgreSQL database, owner-scoped authentication, SSRF protections, and unified `/results/[id]` experience.

No fabricated product listings, prices, specifications, or certifications are returned in normal user flows. External shopping APIs requiring partner credentials honestly report `requires_credentials` or `unavailable`, while opt-in demo catalog data is strictly isolated and labelled `DEMO DATA`.

---

## 2. Files Created and Modified

### Backend — Created
- `backend/app/services/shopping_source_adapters.py`: `ShoppingSourceAdapter` interface, `AmazonIndiaAdapter`, `FlipkartAdapter`, `CromaAdapter`, `RelianceDigitalAdapter`, compliant `fetch_direct_product_urls()`, and opt-in `DEMO_SHOPPING_CATALOG` / `query_demo_catalog()`.
- `backend/app/services/product_matching_service.py`: `build_exact_variant_key()` and `match_shopping_listings()` (`EXACT_MATCH` vs `POSSIBLE_MATCH`, separating RAM, storage, colour, and regional variants).
- `backend/app/services/recommendation_service.py`: `parse_nl_shopping_query()` and `rank_listings_transparently()` (deterministic, requirement-driven ranking without arbitrary AI trust scores).
- `backend/app/services/shopping_search_service.py`: `execute_shopping_search()` orchestrating adapters, matching, ranking, and persistence.
- `backend/app/services/invoice_ocr_service.py`: `redact_customer_pii()` and `extract_invoice_text()` (PyMuPDF digital PDF → Gemini Vision → pytesseract → honest `"unavailable"` fallback).
- `backend/app/services/invoice_extraction_service.py`: `extract_invoice_structured()` for multi-product Indian retail & GST invoice parsing with verbatim snippet verification and missing/ambiguous field flags.
- `backend/app/services/manufacturer_data_service.py`: `fetch_manufacturer_source()` reusing SSRF-safe `fetch_url_safely()` without fabricating datasheets.
- `backend/app/services/product_report_service.py`: `build_provenance_layers()` separating `invoice_extracted`, `seller_reported`, `manufacturer_reported`, and `independently_verified`.
- `backend/app/routes_v3.py`: FastAPI router for `/api/shopping/*` and `/api/invoices/*`.
- `backend/tests/test_shopping_and_invoice.py`: 5 new integration and unit tests covering PII redaction, GST PDF multi-product extraction, IDOR isolation, magic-byte/OCR fallback, NL query parsing, variant matching, and verification pipeline integration.

### Backend — Modified
- `backend/app/config.py`: Added `amazon_paapi_access_key`, `amazon_paapi_secret_key`, `amazon_partner_tag`, `flipkart_affiliate_id`, `flipkart_affiliate_token`, `ALLOWED_INVOICE_EXTENSIONS`, and `FEATURE_SHOPPING` / `FEATURE_INVOICE` flags.
- `backend/app/models.py`: Added `ShoppingSearch`, `ShoppingListing`, `ProductMatch`, `ProductRecommendation`, and `InvoiceExtraction` models.
- `backend/app/schemas.py`: Added optional `provenance_layers` field to `AnalysisDetailOut`.
- `backend/app/routes.py`: Populated `provenance_layers` in `_build_analysis_detail()` via `build_provenance_layers()`.
- `backend/app/main.py`: Mounted `routes_v3.router` under `/api`.

### Frontend — Created
- `frontend/src/lib/types_v3.ts`: TypeScript interfaces for Smart Shopping searches, listings, matches, recommendations, source coverage, and invoice extractions.
- `frontend/src/app/shopping/page.tsx`: Smart Shopping page with natural-language & structured search, budget/category filters, platform source coverage indicators, opt-in DEMO DATA toggle, exact variant grouping, transparent ranking breakdown, and one-click VERIXA verification.
- `frontend/src/app/verify/invoice/page.tsx`: AI Invoice Upload page with drag-and-drop PDF/PNG/JPG upload, extraction preview, multi-item selector, editable confirmation form, optional manufacturer URL input, and private invoice history/download/delete.

### Frontend — Modified
- `frontend/src/lib/types.ts`: Added `provenance_layers` to `AnalysisDetail`.
- `frontend/src/lib/api.ts`: Added typed API client functions for `/api/shopping/*` and `/api/invoices/*`.
- `frontend/src/components/AppShell.tsx`: Added `Smart Shopping` (`/shopping`) and `Upload Bill` (`/verify/invoice`) to `NAV_ITEMS`.
- `frontend/src/components/landing/LandingNav.tsx`: Added `Smart Shopping` and `Upload Bill` links to the public navigation bar.
- `frontend/src/app/settings/page.tsx`: Added `FEATURE_SHOPPING` and `FEATURE_INVOICE` feature flag toggles.
- `frontend/src/app/results/[id]/page.tsx`: Added the **Source Provenance & Proof Boundary** card in the Overview tab, distinguishing invoice-extracted, seller-reported, manufacturer-reported, and independently verified sources as well as completeness vs. verification confidence.

---

## 3. New API Endpoints

### Smart Shopping (`/api/shopping/*`, gated by `FEATURE_SHOPPING` & JWT auth)
- `GET /api/shopping/sources` — Returns platform adapter status (`amazon_in`, `flipkart`, `croma`, `reliance_digital`, `direct_url`) and credential readiness.
- `POST /api/shopping/search` — Executes NL + structured product search, direct product URL fetching, exact variant matching, and transparent ranking.
- `GET /api/shopping/searches` — Lists owner-scoped past shopping searches.
- `POST /api/shopping/verify-listing` — Runs the existing VERIXA verification pipeline on selected listing(s) and returns the completed analysis.

### AI Invoice Upload (`/api/invoices/*`, gated by `FEATURE_INVOICE` & JWT auth)
- `POST /api/invoices/upload` — Accepts PDF/PNG/JPG/JPEG invoices, validates MIME & magic bytes, stores outside web root with SHA-256 + random filename, runs OCR & multi-product extraction, and redacts customer PII before prompt/storage where applicable.
- `GET /api/invoices` — Lists owner-scoped uploaded invoices.
- `GET /api/invoices/{id}` — Fetches owner-scoped invoice extraction details.
- `GET /api/invoices/{id}/download` — Owner-scoped download with `X-Content-Type-Options: nosniff` and safe `Content-Disposition`.
- `POST /api/invoices/{id}/confirm` — User confirms/edits extracted fields and optional manufacturer URL, creating a linked `Product` and running the full VERIXA verification pipeline.
- `DELETE /api/invoices/{id}` — Owner-scoped deletion of both database row and stored file.

---

## 4. Database Changes
Additive tables created via SQLAlchemy `Base.metadata.create_all` without altering or dropping existing tables:
- `shopping_searches` (`ShoppingSearch`)
- `shopping_listings` (`ShoppingListing`)
- `product_matches` (`ProductMatch`)
- `product_recommendations` (`ProductRecommendation`)
- `invoice_extractions` (`InvoiceExtraction`)

---

## 5. Shopping Sources Integrated vs. Credential-Gated
- **Amazon India (`amazon_in`)**: Adapter implemented (`AmazonIndiaAdapter`). Requires `AMAZON_PAAPI_ACCESS_KEY`, `AMAZON_PAAPI_SECRET_KEY`, and `AMAZON_PARTNER_TAG` in environment; returns `requires_credentials` when unset.
- **Flipkart (`flipkart`)**: Adapter implemented (`FlipkartAdapter`). Requires `FLIPKART_AFFILIATE_ID` and `FLIPKART_AFFILIATE_TOKEN`; returns `requires_credentials` when unset.
- **Croma (`croma`) & Reliance Digital (`reliance_digital`)**: Adapters report `unavailable` because no open public search API is provided without anti-bot bypass.
- **Direct Product URLs (`direct_url`)**: Fully active via existing SSRF-protected `fetch_url_safely()` for any user-supplied HTTP/HTTPS product page URLs.
- **Opt-in Demo Catalog (`include_demo=true`)**: Clearly labelled `DEMO DATA` and never mixed into normal user searches.

---

## 6. AI Invoice Extraction & Pipeline Integration
- **OCR Cascade**:
  1. Digital PDFs: Extracted offline via `pymupdf` (`ocr_method="pymupdf_text"`).
  2. Scanned PDFs / PNG / JPG: Uses Gemini Vision when `GEMINI_API_KEY` is configured, or `pytesseract` if Tesseract is installed on the host.
  3. Fallback: When neither Gemini Vision nor Tesseract is available, returns `ocr_method="unavailable"` and `status="ocr_unavailable"` so the user can enter/edit fields manually without fabricated text.
- **PII Redaction**: Customer names, phone numbers, email addresses, and street addresses are redacted via `redact_customer_pii()` before structured extraction.
- **Confirmation & Pipeline**: Confirming an invoice feeds verified invoice text and optional manufacturer URL text into the existing VERIXA orchestrator (`run_verification_pipeline`), preserving all evidence-guard, conflict, missing-field, hidden-condition, and provenance-layer checks.

---

## 7. Tests & Verification Results
All checks below were executed after the final code edit:

1. **Backend `pytest` suite** (`.\.venv\Scripts\python.exe -m pytest -v` in `backend/`):
   - **Result:** `64 passed, 1 warning in 19.89s` (0 failures), covering all v1, v2 security/accuracy, product image, and all 5 new Smart Shopping & Invoice tests.
2. **Frontend TypeScript Check** (`.\node_modules\.bin\tsc.cmd --noEmit` in `frontend/`):
   - **Result:** Exited with code `0` (0 errors).
3. **Frontend Dependency Audit** (`npm audit` in `frontend/`):
   - **Result:** `found 0 vulnerabilities`.
4. **Frontend Production Build** (`npm run build` in `frontend/` on Next.js `15.5.31`):
   - **Result:** Exited with code `0`; all 18 routes compiled and generated cleanly (including `/shopping` and `/verify/invoice`).
5. **Live Server E2E Integration Script** (`e2e_v3_check.py` against `uvicorn` on `127.0.0.1:8000` and `next start` on `127.0.0.1:3000`):
   - Frontend routes `/`, `/shopping`, `/verify/invoice`, `/settings` -> `200 OK`
   - Backend `/api/health` -> `200 OK`
   - `/api/shopping/sources` reports honest credential status (`requires_credentials` for `amazon_in`)
   - Normal shopping search without credentials returns `0` fabricated listings
   - Opt-in DEMO shopping search + `/api/shopping/verify-listing` -> completed analysis
   - `/api/invoices/upload` extracted multi-field GST invoice PDF -> `pending_confirmation`
   - Cross-user IDOR checks on `/api/invoices/{id}`, `/download`, `DELETE` -> `404`
   - `/api/invoices/{id}/confirm` -> completed analysis with `provenance_layers` present in both confirmation response and `GET /api/history/{id}`
   - Invoice download (`%PDF`) & delete verified

---

## 8. Working vs. Partially Implemented & Known Limitations
- **Fully Working:**
  - Owner-scoped auth, upload security (extension + magic-byte validation, SHA-256, outside-web-root storage), SSRF protections, and cross-user IDOR isolation.
  - Digital PDF GST/retail invoice upload, PII redaction, multi-item extraction, editable confirmation form, download, deletion, and VERIXA pipeline integration.
  - Smart Shopping NL query parsing, exact variant matching (`EXACT_MATCH` / `POSSIBLE_MATCH`), transparent requirement ranking, direct product URL verification, and opt-in `DEMO DATA` mode.
  - Unified `/results/[id]` with `Source Provenance & Proof Boundary` card and all v1/v2 tabs.
- **Credential- / Host-Dependent (Partial without external setup):**
  - Live Amazon India & Flipkart search require `AMAZON_PAAPI_*` and `FLIPKART_AFFILIATE_*` credentials.
  - Scanned image/PDF OCR requires either `GEMINI_API_KEY` (Gemini Vision) or a local `tesseract` binary (`pytesseract` is not installed in `.venv` and `tesseract` is not on the host `PATH`).
