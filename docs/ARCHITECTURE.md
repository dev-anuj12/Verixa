# VERIXA v2 Architecture (One-Page Reference)

## Existing Core (Reused Unchanged)
- **Backend (`backend/app/`)**: FastAPI + Pydantic v2 + SQLAlchemy 2.0 + SQLite (PostgreSQL-compatible via `DATABASE_URL`).
  - `config.py`: env settings, category required fields, upload allowlists.
  - `database.py`: engine with `PRAGMA foreign_keys=ON`, `SessionLocal`, `init_db()`.
  - `models.py`: `AppSettings`, `Product`, `AnalysisHistory`, `Source`, `Evidence`, `Specification`, `Claim`, `VerificationResult`, `Comparison`.
  - `engines/`: `evidence_guard.py`, `extraction.py`, `normalization.py`, `conflicts.py`, `missing_info.py`, `claims.py`, `reliability.py`, `freshness.py`, `explanation.py`, `comparison.py`.
  - `services/`: `file_parser.py` (PyMuPDF/DOCX/TXT), `url_fetcher.py` (SSRF-safe httpx+BS4), `pipeline.py`, `pdf_report.py` (ReportLab), `sample_generator.py`.
  - `routes.py`: `/api/upload`, `/api/analyze`, `/api/verify`, `/api/compare`, `/api/history`, `/api/report/{id}`, `/api/dashboard/stats`, `/api/samples`, `/api/settings`, `/api/health`.
- **Frontend (`frontend/src/`)**: Next.js 15 App Router, React 19, TypeScript, Tailwind, Recharts, Lucide.
  - `components/`: `AppShell.tsx`, `StatusBadge.tsx`, `EvidencePanel.tsx`.
  - `lib/`: `api.ts`, `types.ts`.
  - Pages: `/`, `/dashboard`, `/verify`, `/results/[id]`, `/compare`, `/history`, `/reports`, `/settings`.

## v2 Additive Extensions & Plug-in Points

### Platform Layer (before Phase 1)
- **Auth (`backend/app/auth.py` + `models.User`)**: PBKDF2-HMAC-SHA256 password hashing (stdlib `hashlib.pbkdf2_hmac`), HS256 JWT tokens (`PyJWT` or stdlib HMAC-SHA256 signed JWT — stdlib avoids extra dependency risk), `get_current_user` dependency. Demo user seeded (`demo@verixa.local` / `verixa-demo-2026`). Backward-compatible default: existing tables get additive `owner_id` column via safe SQLite `ALTER TABLE` migration helper in `database.py`.
- **Files (`models.StoredFile` / `VaultItem`)**: SHA-256 hash, original filename, MIME type, random UUID name stored in `backend/uploads/` (outside web root), owner-checked download endpoint.
- **Feature Flags (`AppSettings` + `config.py`)**: `FEATURE_IDENTITY`, `FEATURE_LEDGER`, `FEATURE_CONDITIONS`, `FEATURE_NETWORK`, `FEATURE_LIMITATIONS`, `FEATURE_CERTS`, `FEATURE_COMPLAINTS`, `FEATURE_VAULT`, `FEATURE_ORCHESTRATOR` (all default `True`). Configurable `min_review_count` (default `5`).

### Phase 1: Exact Product Identity Checker + Promise Ledger
- **Engines**: `engines/identity.py` (field extraction + rule table → `EXACT_MATCH | POSSIBLE_MATCH | VARIANT_MISMATCH | INSUFFICIENT_INFO`; non-exact sources excluded from `detect_conflicts`), `engines/ledger.py` (immutable timestamped snapshot hash + diff → `added | removed | changed | VARIANT_DIFFERENCE`).
- **Tables**: `product_identities`, `promise_snapshots`, `snapshot_diffs`.
- **Endpoints**: `GET /api/analyses/{id}/identity`, `GET /api/products/{id}/snapshots`, `GET /api/products/{id}/snapshots/diff?from=&to=`.

### Phase 2: Hidden Purchase Conditions + Claim Contradiction Network
- **Engines**: `engines/conditions.py` (Gemini/rule clause detector + `evidence_guard` quote check; neutral phrasing "condition to be aware of"), `engines/network.py` (deterministic graph builder from `Claim`, `VerificationResult`, `Evidence`, `Source`).
- **Tables**: `purchase_conditions`.
- **Endpoints**: `GET /api/analyses/{id}/conditions`, `GET /api/analyses/{id}/network`.
- **UI**: Conditions card + React Flow (`@xyflow/react`) interactive contradiction graph with accessible list toggle on `/results/[id]`.

### Phase 3: Confidence & Limitations + Certification Verification
- **Engines**: `engines/limitations.py` (transparent counts/ratios: sources used/fetched/failed/undated/outdated, fields covered vs applicable, single-source fields — never merged with claim truth), `engines/certifications.py` (config regex patterns for BIS CRS/ISI/IS, `CertificationVerifier` ABC, honest `UnavailableExternalVerifier` returning `UNABLE_TO_VERIFY`, manual official record matcher → `VERIFIED | NOT_FOUND | MISMATCH | EXPIRED | UNABLE_TO_VERIFY`).
- **Tables**: `certification_checks`.
- **Endpoints**: `GET /api/analyses/{id}/limitations`, `GET /api/analyses/{id}/certifications`, `POST /api/certifications/{id}/manual-record`.

### Phase 4: Complaint Patterns + Evidence Vault
- **Engines**: `engines/complaints.py` (CSV/TXT/JSON review parser, fixed taxonomy: `battery | overheating | durability | performance | display | support | other`, customer-reported excerpts, configurable minimum review count guard → insufficient-data state).
- **Tables**: `review_batches`, `review_items`, `vault_items`.
- **Endpoints**: `POST /api/analyses/{id}/reviews`, `GET /api/analyses/{id}/complaints`, `GET/POST/DELETE /api/vault`, `GET /api/vault/{id}/download`.
- **UI**: Complaints panel on `/results/[id]` + new `/vault` page in sidebar.

### Phase 5: Orchestrator
- **Service**: `services/orchestrator.py` running task graph across Product Identity, Evidence Verification, Purchase Risk, Complaint Analysis, and Consumer Protection steps with `AnalysisStepLog` persistence (inputs, outputs, duration_ms, status, error). Graceful per-step degradation added to limitations.
- **Tables**: `analysis_step_logs`.
- **Endpoints**: `GET /api/analyses/{id}/steps` (also embedded in detail payload).
- **UI**: Expandable "Analysis steps" panel on `/results/[id]`.

### Existing Sample Data & Tests
- Extend `services/sample_generator.py` with: Aero 14 regional variant TXT, Aero 14 v2 snapshot TXT (warranty changed, one claim removed), return-policy TXT (restocking fee + non-returnable), 40-row reviews CSV (recurring battery/overheating), BIS certification numbers (match/mismatch/unverifiable) + sample official CRS record TXT.
- Additive auth/login bar & `/login` page (with one-click demo sign-in using seeded `demo@verixa.local` account).
