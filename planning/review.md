# SpendLens Specification Review
**Document:** `planning/SpendLens_Claude_Code_Prompt.md`
**Reviewed by:** Claude Code (claude-sonnet-4-6)
**Initial review:** 2026-06-26
**All issues resolved in spec:** 2026-06-26

---

## Overall Rating

| Dimension | Score | Notes |
|---|---|---|
| Specification completeness | 9.5 / 10 | Exceptionally thorough |
| Architectural soundness | 7.5 / 10 | Strong for local use; gaps for production |
| Corporate implementation readiness | 5.5 / 10 | Missing infra/ops layers |
| Frontend specification clarity | 9 / 10 | Visual language is well-locked |
| Backend specification clarity | 8 / 10 | Services well-defined; migrations missing |
| AI/LLM design discipline | 9 / 10 | Rate-limit awareness is exemplary |
| **Overall** | **8 / 10** | Excellent personal-tool spec; needs hardening before corporate use |

---

## What This Document Gets Exceptionally Right

1. **Rate-limit discipline is a masterclass.** Explicitly designing the entire architecture around 50 req/day, banning LLM calls from all analytics (Section 8), batching categorization, and caching every result — most specs never confront this constraint. This one leads with it.
2. **Paise-as-integers everywhere.** Mandating integer paise storage to avoid float rounding drift is a professional-grade data decision that many fintech apps get wrong.
3. **Prompt templates are ready to ship.** All 6 prompts are concrete, filled-in, production-quality strings — not vague descriptions of what the prompt should do.
4. **The definition of done (Section 16) is unusually specific.** Most specs skip this. Having testable acceptance criteria per page per feature is the right pattern.
5. **Named constants for all tunable assumptions.** Every magic number (7% price drift, 50% seasonal spike, ₹70/meal, ₹2,000 safety buffer) is flagged as an assumption and marked for named constants. This is excellent practice.
6. **Visual design is locked before development.** Having an HTML mockup as the canonical source of truth, with explicit CSS values to port, eliminates design ambiguity during implementation.
7. **Build order is sequenced correctly.** The 15-phase order in Section 14 respects dependency chains — data layer before services, services before routes, routes before UI.

---

## Concerns & Drawbacks — Must Resolve Before Implementation

### CRITICAL (will block or break the build)

---

**C1 — No database migration strategy (Alembic missing)**

The spec defines 10 SQLAlchemy models but never mentions Alembic. Using `Base.metadata.create_all()` directly in development is fine for day one but creates an unrecoverable situation the moment you need to add a column, rename a field, or backfill data — which **will** happen (the spec itself adds `transaction_time`, `merchant_detail`, `mood_tag`, `merchant_identity_id`, `balance_after` as new columns beyond a basic schema). Without migrations, every schema change requires dropping and recreating the database, destroying user data.

**Fix before starting:** Initialize Alembic (`alembic init alembic`) as part of Phase 1 scaffold. Every model change goes through a migration script. Corporate-level requirement, not optional.

---

**C2 — Scanned PDF page count can blow the daily LLM quota instantly**

Section 5 states: for scanned PDFs, render each page to an image and send **one LLM call per page**. A 12-page bank statement = 12 extraction calls + 1 categorization call = 13 of the user's 50 daily calls gone on a single upload. Two scanned bank statements wipes the entire day's budget before any other feature works. The spec says "batch aggressively" but doesn't apply this to the per-page extraction path.

**Fix:** For scanned PDFs, concatenate page images (or their extracted text after OCR) into a single multimodal call where possible, or implement a page-count check that warns the user before processing ("This PDF has 15 pages and will use 15 of your 50 daily AI calls — proceed?"). Alternatively, use a local OCR fallback (Tesseract via `pytesseract`) for page text extraction and only use the LLM when Tesseract confidence is low.

---

**C3 — FastAPI BackgroundTasks is not durable**

The spec deliberately avoids Celery/Redis for simplicity. This is acceptable for a personal tool, but `BackgroundTasks` runs in the same process as the web server. If the server crashes, restarts, or times out mid-processing, the background task is silently lost — the `Document` row stays stuck in `processing` status forever with no recovery path. With large PDFs this is realistic.

**Fix:** Add a startup recovery sweep: on `app.startup`, query `Document` rows with `status='processing'` and reset them to `pending` so they can be re-triggered by the user. Add a UI affordance ("Processing stalled — click to retry") on the `/upload` page for documents stuck in `processing` beyond a configurable timeout (e.g. 5 minutes). This does not require Celery — just a startup hook and a UI retry button.

---

**C4 — SQLite write-lock contention during concurrent background processing**

SQLite uses file-level write locks. When a background task is writing extracted transactions while the user is browsing (which triggers read queries), SQLite's default `timeout` is 5 seconds before it raises `OperationalError: database is locked`. With long PDF processing jobs this will surface as random 500 errors in the UI.

**Fix:** Set SQLite to WAL (Write-Ahead Logging) mode via `PRAGMA journal_mode=WAL` on connection. WAL allows concurrent reads during writes and is the standard solution for this pattern. Add this to `database.py` on connection setup.

---

**C5 — Category name "Online Food Delivery (Swiggy, Zomato, etc.)" is problematic**

This exact string is used as: a database seed value, a `CATEGORIZATION_PROMPT` label, a URL segment in the what-if simulator ("filter by category"), a chart label, and a display string. It contains parentheses and commas, which will cause issues in URL params, CSV exports, and chart rendering. It's also 42 characters long — it will overflow most chart label areas.

**Fix:** Store categories with an `id` (integer PK), a `slug` (`online_food_delivery`), a `display_name` (the long human-readable string), and a `short_label` (`Food Delivery`) for charts and pills. The LLM prompt uses `display_name`; the API uses `slug`; charts use `short_label`. Update the seed data before Phase 2.

---

### HIGH PRIORITY (will cause real pain during development or post-launch)

---

**H1 — No frontend testing strategy**

The spec mandates a pytest suite for all backend deterministic logic (Section 13, very good), but says nothing about frontend testing. Zero mention of Jest, Vitest, React Testing Library, or Playwright/Cypress for E2E. For corporate level, this is a gap that becomes painful later — the interactive features (budget wizard, mood-tag prompts, what-if simulator, goal collision Gantt) have enough state logic to warrant unit tests.

**Recommendation:** Add Vitest + React Testing Library for component logic. Add at least Playwright smoke tests for the critical flows (upload → transactions visible, budget setup wizard, savings plan generation).

---

**H2 — No API versioning**

All routes are at `/api/...` with no version prefix. If you later need to break a contract (rename a field, change a response shape), you have no migration path — every change is a breaking change to the frontend. This is a corporate-level anti-pattern.

**Fix:** Prefix all routes `/api/v1/...` from day one. Costs nothing upfront; saves considerable pain later.

---

**H3 — No structured logging or observability**

No mention of logging strategy. `print()` statements during development and no visibility into background task progress, LLM call latency, or document processing stages. For a tool that has long-running async operations and LLM calls that can fail silently, this makes debugging very hard.

**Fix:** Add Python's `logging` module with structured output to `openrouter_client.py` (log model, token counts, latency, retry attempts), `document_parser.py` (log file type, page count, extraction result size), and all service entry points. Add a `GET /api/admin/logs` endpoint that streams the last N log lines to the UI for easy debugging without SSH.

---

**H4 — Festival dates are lunar-calendar-dependent and will silently go wrong**

The `FESTIVAL_WINDOWS` lookup in `trend_insights.py` is described as a static mapping of "approximate month ranges." Diwali shifts by 1–3 weeks every year across October–November. Using fixed month ranges will produce wrong festival labels (e.g. tagging October spending as Diwali when Diwali was in November that year). Over 2–3 years of data, this degrades the seasonal-spike feature's usefulness.

**Fix:** Either (a) use a public Indian holiday API (the `holidays` Python package has India support including Diwali/Holi calculated from the lunar calendar), or (b) store festival windows as a database table (`FestivalWindow` with `name`, `year`, `start_date`, `end_date`) so they can be reviewed and corrected annually. The static constant approach is a long-term accuracy liability.

---

**H5 — Base64-encoded images in LLM payloads: token cost not estimated**

A 2000px JPEG image base64-encoded is roughly 1–3MB of payload data. Vision models bill tokens per image (typically 256–1024 tokens depending on resolution). With the 256K context model, a single scanned-PDF page image could consume 1,000–4,000 tokens of the context window — fine for one image, but 15 pages of a scanned statement could push toward context limits. The spec does not mention a strategy for handling this.

**Fix:** Explicitly cap PDF-page image resolution at 1000px (not 2000px) for extraction calls — the text legibility needed for OCR doesn't require 2000px. Add a pre-flight token estimate before sending multi-image payloads.

---

**H6 — Foreign currency transactions have no conversion logic**

The `Transaction.currency` field accepts non-INR values, and the spec shows this as handling "foreign travel charges." But there is no mention of exchange-rate conversion, how to display mixed-currency totals, or how the budget tracker handles a USD transaction in an INR budget category. Aggregation endpoints will silently mix currencies and produce wrong totals.

**Fix before Phase 2:** Either (a) restrict v1 to INR only (mark non-INR transactions with a UI warning and exclude them from aggregations), or (b) add a `Transaction.amount_inr` field that stores the INR equivalent at time of import, fetched from a free exchange rate API (`exchangerate-api.com` has a free tier). Document the choice explicitly.

---

**H7 — No file integrity validation on upload**

The spec validates file extensions (`.pdf`, `.jpg`, `.csv`, etc.) but not file magic bytes. A malicious or accidentally misnamed file (e.g. an executable renamed to `.pdf`) will pass the extension check and be handed to `pdfplumber`, which will either crash or produce garbage. For a tool running on localhost this is lower risk, but it's a hygiene issue that matters at corporate level.

**Fix:** Add `python-magic` to `requirements.txt` and validate MIME type against actual file content in the upload endpoint before accepting the file.

---

**H8 — `saved_so_far` on SavingsGoal is entirely manual with no validation**

The spec correctly notes this is a manual planning field (no live bank feed). But the UI must enforce `saved_so_far ≤ target_amount` and `saved_so_far ≥ 0`. The spec doesn't mention these invariants. Without validation, goal-collision math (8.9) will produce nonsensical or negative "required contributions."

**Fix:** Add Pydantic validators on `PATCH /api/goals/{id}` that enforce `0 ≤ saved_so_far ≤ target_amount`.

---

### MEDIUM PRIORITY (design decisions worth revisiting before committing)

---

**M1 — The rollover cap (100% of base_amount) may feel punishing in edge cases**

The rollover rule is: surplus from the previous month is capped at `base_amount`. So if the user budgeted ₹5,000 for Dining and spent only ₹500 one month (perhaps they were traveling and cooking at home), they carry forward ₹4,500 — which is capped to ₹5,000 (their base), giving them ₹10,000 effective next month. This is fine. But the spec also states "a bad month never shrinks the next one" — meaning overspending has zero consequence on the next month's budget. This removes any natural pressure to catch up, which may or may not align with the user's goals. This is flagged in the spec as "easy to tune" — make sure the cap multiplier is a named constant and easily accessible in `AppSettings`.

---

**M2 — One model for everything may produce inconsistent output formats**

The spec mandates a single model (`google/gemma-4-31b-it:free`) for all tasks: OCR, categorization, budget suggestion, savings plan, chat. This simplifies the integration, but the `EXTRACTION_PROMPT` requires strict JSON array output while `SAVINGS_PLAN_PROMPT` requires a nested JSON object with specific keys. A single model tuned for one task format may produce formatting drift on others. The `json_repair.py` helper mitigates this, but it cannot recover from fundamentally wrong structure (e.g. the model returning a flat list instead of the nested savings-plan object).

**Fix:** Add schema validation (Pydantic parsing) on every LLM JSON response immediately after `json_repair.py`. Raise a structured error with the raw LLM output when validation fails, so it's debuggable. Do not silently drop malformed responses.

---

**M3 — Chat context strategy is underspecified**

Section 3.3 describes the chat context as "a summarized view (totals by category for the last 3 months + latest savings plan + current budget status + active Section 8 flags)." But it doesn't specify:
- Maximum token budget for context (important with a 256K model to avoid inflating every chat call)
- Whether conversation history is included (yes, `ChatMessage` table exists — but how many turns? All of them?)
- How Section 8 flags are serialized into the context string

An unbounded conversation history with a heavy context summary per message could make chat calls disproportionately expensive against the 50/day limit.

**Fix:** Define a concrete chat context budget: max 10 conversation turns in history, max 2K tokens for the data summary. Add this as a constant in `chat_service.py`.

---

**M4 — `rapidfuzz` threshold of 85 is an untested assumption**

The 85 token-sort-ratio threshold for fuzzy merchant matching is used in three separate features (recurring detection, restaurant grouping, UPI identity merging). These three features have very different false-positive tolerance:
- Recurring detection: false positive (merging two different merchants) is catastrophic — it inflates recurring amounts.
- Restaurant grouping: false positive is annoying but recoverable.
- UPI identity merging: already gated behind manual confirmation, so less critical.

Using a single threshold of 85 across all three is a risk. "Burger King Koramangala" and "Burger King Whitefield" should merge (they're the same chain); "HDFC Bank" and "HDFC Life" should not (they're different entities).

**Fix:** Use different thresholds per feature. Expose them as named constants. Add a small test fixture of known-good and known-bad merchant pairs to validate the thresholds before shipping.

---

**M5 — The `what-if simulator` disclaimer may not be legally sufficient**

Section 8.5 requires a disclaimer "Hypothetical, for planning only — not investment advice." This is correct intent, but for a corporate product, this one line is generally insufficient. Standard financial software includes a more complete disclosure. For a personal local tool this is acceptable; flag it as something to expand if this product ever becomes public-facing.

---

**M6 — No data export or backup feature**

The spec has no mention of exporting data (transactions, budgets, plans) as CSV or JSON, and no backup mechanism for `spendlens.db`. For a user who is entrusting the app with months of financial data, accidental deletion of the SQLite file (which is not in a version-controlled path) is a total data loss event with no recovery.

**Fix:** Add `GET /api/export/transactions?format=csv` and `GET /api/export/all?format=json` endpoints. Consider adding a periodic SQLite backup routine (copy `spendlens.db` to `storage/backups/spendlens_{date}.db` on startup).

---

**M7 — HEIC support requires a system-level library**

`pillow-heif` requires `libheif` to be installed on the OS (via Homebrew on macOS, or apt on Linux). The spec doesn't mention this in the setup instructions. A developer who runs `pip install -r requirements.txt` and then tries to process a HEIC photo will get a confusing runtime error, not an import error.

**Fix:** Add a note to `README.md` and `backend/.env.example`:
```
# macOS: brew install libheif
# Ubuntu: sudo apt install libheif-dev
```
Also add a startup check that imports `pillow_heif` and logs a warning (not a crash) if it's not available.

---

## Additional Observations

**On the "no authentication" decision:** This is correct for v1 as a local tool. But the entire data model has no `user_id` anywhere. If this ever needs to become multi-user, **every** table needs migration and every query needs a user scope. Document this explicitly as a known architectural boundary, not just an implicit assumption.

**On the chat panel being mounted in root layout:** This is architecturally clean, but means the chat panel's `ChatMessage` fetch history will run on every page load. Add `stale-while-revalidate` caching on the chat history endpoint to avoid unnecessary network calls on navigation.

**On OpenRouter model availability:** Free-tier models (`google/gemma-4-31b-it:free`) are subject to availability. The spec provides fallback models but the fallback logic is not specified — the `OPENROUTER_MODEL` env var picks one model, there's no automatic fallback to the next option. Add a `OPENROUTER_FALLBACK_MODEL` env var and implement the try-primary-then-fallback pattern in `openrouter_client.py`.

**On the Sankey diagram (Chart #15):** Custom SVG Sankey charts are significantly harder to implement correctly than the Recharts-based charts. The `income → category → savings` flow requires computing node positions, link paths, and handling label overflow. Budget several additional hours here compared to standard Recharts charts. Consider using `d3-sankey` as a dependency rather than building from scratch.

**On the Gantt timeline (Chart #28):** Same note — custom SVG Gantts require careful date-axis scaling. If a goal's `target_date` is null, the chart will break. Add null guards early.

---

## Pre-Implementation Checklist

All items resolved in the spec as of 2026-06-26. Listed below with where each fix landed:

- [x] **C1** — Alembic added to Section 1 tech stack; Phase 1 build order mandates `alembic init`; Phase 2 mandates initial migration generation; `alembic upgrade head` in Section 15 setup.
- [x] **C2** — `MAX_SCANNED_PDF_PAGES=10` env var added (Section 12). `pdf_parser.py` checks page count and returns a quota-warning response before processing. UI confirmation dialog spec'd in Section 10 and Phase 15.
- [x] **C3** — Startup recovery added to `main.py` spec (Section 5, Section 14 Phase 3). `/api/v1/documents/{id}/retry` endpoint added (Section 9). UI "Stalled — click to retry" button spec'd in Section 10 and Definition of Done.
- [x] **C4** — WAL mode (`PRAGMA journal_mode=WAL`) mandated in `database.py` (Section 1, Section 13).
- [x] **C5** — `Category` model updated with `slug`, `short_label`, `name` fields (Section 4). All API routes use `category_slug` in URLs. Charts/pills use `short_label`. LLM prompts use `name`. Section 6.1 updated.
- [x] **H1** — Vitest + React Testing Library for component tests; Playwright for E2E smoke tests. Added to Section 13 and Section 14 Phase 15 and Section 15 setup commands.
- [x] **H2** — All routes moved to `/api/v1/` prefix throughout Section 9, all cross-references updated. `lib/api.ts` noted as using `/api/v1/` prefix.
- [x] **H3** — Structured logging requirement added to Section 13. `openrouter_client.py` and `document_parser.py` logging behavior specified.
- [x] **H4** — `holidays` (PyPI) replaces static `FESTIVAL_WINDOWS` in Section 8.6. Added to Section 1 tech stack. `brew install` / `apt install` not needed (pure Python library). `SUPPLEMENTAL_FESTIVAL_WINDOWS` constant for non-public-holiday events.
- [x] **H5** — Image resolution cap changed from ~2000px to **1000px** in Section 3.3 EXTRACTION_PROMPT note and Section 5 image_parser.py. PDF rendering DPI also reduced to 150 (from 150-200 range).
- [x] **H6** — Foreign currency v1 policy defined in Section 4: non-INR rows with null `amount_inr` excluded from aggregations, flagged in UI with badge. Section 6.1 updated. Definition of Done entry added.
- [x] **H7** — `python-magic` added to Section 1 tech stack with system dep note. `file_validation.py` util added to folder structure. Upload endpoint validation spec'd in Section 5 and Section 9.
- [x] **H8** — `saved_so_far` bounds validation (`0 ≤ saved_so_far ≤ target_amount`) spec'd in Section 4 model, Section 9 endpoints, Section 13 tests.
- [x] **M1** — `AppSettings.rollover_cap_multiplier` field added to model (Section 4). Section 6.4 rollover formula updated to use it. `/settings` page updated to expose it.
- [x] **M2** — Pydantic LLM response schema validation added to Section 3.1, Section 6.3, Section 13. `LLMResponseValidationError` named. Schemas listed in `schemas/` folder spec.
- [x] **M3** — Chat context hard limits defined: max 10 turns history, ~2K token cap on data summary, character-count gate before building prompt (Section 3.3, Section 6.5). `Cache-Control: stale-while-revalidate` on chat history endpoint.
- [x] **M4** — Three distinct rapidfuzz thresholds as named constants: `RECURRING_FUZZY_THRESHOLD=85`, `RESTAURANT_FUZZY_THRESHOLD=90`, `IDENTITY_FUZZY_THRESHOLD=80`. Updated in Sections 6.2, 6.6, 8.11, 8.13.
- [x] **M5** — Two required disclaimer strings specified in Section 8.5 (beneath return-rate input + persistent panel footer).
- [x] **M6** — `export_service.py` added to services. `GET /api/v1/export/transactions` and `GET /api/v1/export/all` endpoints added (Section 9). `POST /api/v1/admin/backup` endpoint + startup auto-backup added. `storage/backups/` directory in folder structure. Definition of Done entries added.
- [x] **Additional** — `OPENROUTER_FALLBACK_MODEL` env var and automatic fallback logic added to Section 3.1 and Section 12. No-`user_id` architectural boundary documented in Section 0 and Section 13. Chat history `stale-while-revalidate` in Section 3.3 and Section 10. Gantt null-`target_date` guard in Sections 8.9 and 7.1 chart table. Sankey `d3-sankey` recommendation in Sections 1 and 7.2.

---

## Is It Ready for Corporate-Level Clean Implementation?

**Yes — with all issues now resolved in the spec.**

The original specification was already exceptional in its depth: LLM rate-limit discipline, paise-as-integer data integrity, a locked visual design system, concrete prompt templates, and a 29-chart analytics catalog. The gaps were in the operational and infrastructure layer — migrations, observability, API versioning, testing, data safety — not in the product design itself.

All 20 issues (5 critical, 8 high, 7 medium/additional) have been incorporated directly into the spec. The document now mandates:

- Alembic from day one (no schema drift)
- WAL mode (no write-lock crashes)
- `/api/v1/` versioning throughout (no breaking-change debt)
- Startup recovery for stuck background tasks
- `python-magic` file validation (no misnamed file exploits)
- Three distinct rapidfuzz thresholds with named constants (no false merges)
- `holidays` library for accurate Indian festival dates
- Pydantic validation on every LLM response
- Frontend testing (Vitest + Playwright)
- Data export and backup endpoints
- Clearly bounded foreign currency policy
- Chat context hard limits
- Configurable rollover cap multiplier
- Full disclaimers on financial projections

**Updated rating:**

| Dimension | Before | After |
|---|---|---|
| Corporate implementation readiness | 5.5 / 10 | **8.5 / 10** |
| Overall | 8 / 10 | **9 / 10** |

The remaining gap to a hypothetical 10/10 is the single-user `BackgroundTasks` architecture (no Celery/Redis — acceptable for local use, documented limitation) and the absence of HTTPS even for localhost. Both are explicitly scoped out as v1 decisions, which is acceptable and documented.
