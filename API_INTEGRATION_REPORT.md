# VERIXA — API Key Configuration & Integration Report

## 1. All APIs Identified
1. **Google Gemini API (`google-genai` SDK)** — AI extraction (product specs, claims, identity fields, hidden purchase conditions, multi-product GST/retail invoices), OCR Vision fallback (`invoice_ocr_service.py`), review tagging, and plain-language consumer explanations.
2. **Amazon India Product Advertising API 5.0 (PA-API 5.0)** — Authorized product search and metadata retrieval (`webservices.amazon.in/paapi5/searchitems`) using AWS Signature Version 4 (SigV4).
3. **Flipkart Affiliate Product Feed API** — Authorized product search (`https://affiliate-api.flipkart.net/affiliate/1.0/search.json`) with `Fk-Affiliate-Id` and `Fk-Affiliate-Token` headers and `nextUrl` pagination.
4. **Croma & Reliance Digital** — No open public search API is available without scraping/bypassing anti-bot protections. Handled honestly as `unavailable` for automated search, with direct public product URL inspection supported via the built-in SSRF-protected fetcher.
5. **Direct Product URL Fetcher (Built-in)** — Compliant HTTP/HTTPS page & metadata extraction (`fetch_url_safely` in `backend/app/services/url_fetcher.py`) with private-IP blocking, DNS-rebinding/redirect validation, 10s timeout, and 2 MB size cap.

---

## 2. APIs Actually Integrated & Connection Status
- **Google Gemini API (`google-genai`)**: **Integrated and Live-Verified**
  - Configured in `backend/.env` with `GEMINI_MODEL=gemini-3.5-flash-lite` (note: testing showed `gemini-2.5-flash` returns `404 NOT_FOUND` for new keys, so `gemini-3.5-flash-lite` is now the default).
  - Live authenticated `generate_content` test succeeded (`status: "connected"`).
  - Deterministic `local_demo` fallback remains intact for rate limits (`429`), auth errors (`401/403`), timeouts, and malformed responses.
- **Amazon India PA-API 5.0**: **Adapter & AWS SigV4 Signing Implemented (Awaiting Partner Credentials)**
  - Real AWS SigV4 signing, `ItemPage` pagination, `429` rate-limit handling, `401/403` auth failure handling, timeout handling, and `RetrievedListing` normalization are implemented and unit-tested with mocked HTTP responses.
  - Live connection is **not yet tested** because `AMAZON_PAAPI_ACCESS_KEY`, `AMAZON_PAAPI_SECRET_KEY`, and `AMAZON_PARTNER_TAG` are not set.
- **Flipkart Affiliate API**: **Adapter Implemented (Awaiting Partner Credentials)**
  - Token header auth, `nextUrl` pagination, `401/403` expired-token handling, `429` rate-limit handling, and timeout handling are implemented and unit-tested with mocked HTTP responses.
  - Live connection is **not yet tested** because `FLIPKART_AFFILIATE_ID` and `FLIPKART_AFFILIATE_TOKEN` are not set.
- **Direct Product URL Fetcher**: **Integrated and Active** (no external API key required).
- **Admin Settings Integration Panel**: **Integrated** via `GET /api/integrations/status`, `POST /api/integrations/test`, and the **API Integrations** card on `/settings`.

---

## 3. Required Environment Variable Names

### Backend (`backend/.env`)
| Variable | Required / Optional | Purpose |
|---|---|---|
| `ENV` | Optional (`development` / `production`) | Controls environment security mode |
| `DATABASE_URL` | Required (default SQLite) | SQLAlchemy database connection string |
| `SECRET_KEY` | **Required in production** (min 32 chars) | JWT signing secret |
| `GEMINI_API_KEY` | Optional (enables Gemini AI; falls back to `local_demo` if unset) | Google Gemini API authentication |
| `GEMINI_MODEL` | Optional (default `gemini-3.5-flash-lite`) | Gemini model identifier |
| `FRONTEND_ORIGINS` | Optional | Comma-separated CORS allowlist |
| `AMAZON_PAAPI_ACCESS_KEY` | Optional | Amazon PA-API 5.0 Access Key |
| `AMAZON_PAAPI_SECRET_KEY` | Optional | Amazon PA-API 5.0 Secret Key |
| `AMAZON_PARTNER_TAG` | Optional | Amazon Associates India Partner Tag (e.g. `yourtag-21`) |
| `AMAZON_PAAPI_HOST` | Optional (default `webservices.amazon.in`) | Amazon PA-API regional host |
| `AMAZON_PAAPI_REGION` | Optional (default `eu-west-1`) | AWS signing region for India marketplace |
| `FLIPKART_AFFILIATE_ID` | Optional | Flipkart Affiliate tracking ID |
| `FLIPKART_AFFILIATE_TOKEN` | Optional | Flipkart Affiliate API token |

### Frontend (`frontend/.env.local`)
| Variable | Required / Optional | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Optional (default `http://localhost:8000`) | Backend API base URL |
| `NEXT_PUBLIC_CONTACT_EMAIL` | Optional | Public contact email on `/contact` |

---

## 4. Where to Obtain Each Credential
- **Google Gemini API (`GEMINI_API_KEY`)**: Google AI Studio — https://aistudio.google.com/apikey
- **Amazon India PA-API 5.0 (`AMAZON_PAAPI_*`, `AMAZON_PARTNER_TAG`)**: Amazon Associates India Central → Tools → Product Advertising API — https://webservices.amazon.in/paapi5/documentation/
- **Flipkart Affiliate API (`FLIPKART_AFFILIATE_ID`, `FLIPKART_AFFILIATE_TOKEN`)**: Flipkart Affiliate Portal → API Token section — https://affiliate.flipkart.com/api-docs

---

## 5. Configuration Instructions
1. Copy `.env.example` to `backend/.env` (`.env` is already listed in `.gitignore`).
2. Set `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-3.5-flash-lite` in `backend/.env`.
3. (Optional) Add Amazon PA-API 5.0 and/or Flipkart Affiliate credentials to `backend/.env`.
4. In production (`ENV=production`), set `SECRET_KEY` to a random string of at least 32 characters (enforced at startup by `validate_startup_config()`).
5. Start the backend (`uvicorn app.main:app --host 127.0.0.1 --port 8000`) and open `/settings` in the frontend to view connection status and click **Test Connection** without ever exposing keys in the browser.

---

## 6. Tests Executed and Results
All checks ran after the final code edit:

1. **Backend `pytest` suite** (`.\.venv\Scripts\python.exe -m pytest -v` in `backend/`):
   - **Result:** `69 passed, 1 warning in 26.83s` (0 failures).
   - New integration tests in `backend/tests/test_api_integrations.py` verified:
     - Startup config validation warnings (missing Gemini key, partial Amazon/Flipkart credentials) and production `SECRET_KEY` enforcement.
     - Gemini missing key (`not_configured`), invalid key (`auth_failed`), rate limit (`rate_limited`), timeout (`timeout`), deterministic `local_demo` fallback on API failure, and valid response (`connected`).
     - Amazon PA-API 5.0 AWS SigV4 header signing, response normalization, `429` rate limit, `403` auth failure, and `httpx.TimeoutException`.
     - Flipkart Affiliate API `nextUrl` pagination and `401` expired token handling.
     - Secret leakage prevention across `/api/health`, `/api/settings`, `/api/integrations/status`, and application logs.
2. **Frontend TypeScript Check** (`.\node_modules\.bin\tsc.cmd --noEmit` in `frontend/`):
   - **Result:** Exited with code `0` (0 errors).
3. **Frontend Production Build** (`npm run build` in `frontend/` on Next.js `15.5.31`):
   - **Result:** Exited with code `0`; all 18 routes compiled cleanly.
4. **Live Authenticated Verification** (against `uvicorn` on `127.0.0.1:8000` and `next start` on `127.0.0.1:3000`):
   - `/settings` returned HTTP `200`.
   - `/api/health` returned `mode="gemini"` and `gemini_configured=true`.
   - `GET /api/integrations/status` returned all 5 providers with zero exposed secrets.
   - `POST /api/integrations/test` (`{"provider_id": "gemini"}`) executed a live Gemini API request and returned `{"provider_id": "gemini", "ok": true, "status": "connected", "message": "Authenticated with Gemini model 'gemini-3.5-flash-lite'."}` and recorded `last_successful_connection`.

---

## 7. Missing Credentials & Remaining Integrations
- **Amazon India PA-API 5.0**: Awaiting `AMAZON_PAAPI_ACCESS_KEY`, `AMAZON_PAAPI_SECRET_KEY`, and `AMAZON_PARTNER_TAG` to perform a live authenticated search test.
- **Flipkart Affiliate API**: Awaiting `FLIPKART_AFFILIATE_ID` and `FLIPKART_AFFILIATE_TOKEN` to perform a live authenticated search test.
- **Croma / Reliance Digital**: No official public search API exists; direct public product URLs remain the compliant path.
