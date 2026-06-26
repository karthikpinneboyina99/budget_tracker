# SpendLens — Full Build Specification & Prompt for Claude Code

> Paste this entire document into Claude Code as your initial prompt. It contains every architectural, functional, visual, and implementation decision needed to build the app end-to-end without further clarification. Two HTML mockups (`SpendLens_Design_Mockup.html` and the locked-in `SpendLens_Design_Mockup_v2.html`) in planning folder accompany this spec as the canonical visual reference — open `v2` in a browser before implementing the frontend. Follow the phased build order in Section 14.

## 0. One-paragraph brief

Build **SpendLens**, a personal finance analyzer web app for an **Indian user (currency: INR/₹)** with a **Next.js (TypeScript, App Router)** frontend and a **FastAPI (Python)** backend. The user uploads financial documents — bank statement PDFs, photographed/scanned receipts and bills, or CSV/Excel exports — and the app extracts every transaction, auto-categorizes spending (including Indian-specific patterns like UPI food-delivery orders from Swiggy/Zomato), tracks an AI-assisted **monthly budget with rollover**, detects recurring subscriptions/bills, surfaces a rich set of charts and breakdowns down to the merchant/restaurant level, runs a deep deterministic **behavioral & forecasting intelligence layer** (lifestyle-creep detection, price-drift tracking, cash-flow forecasting, seasonal sinking funds, no-spend streaks, round-up savings, mood-tagged spending, goal-collision checking, UPI identity merging, subscription-overlap detection, bill-renegotiation nudges — Section 8), generates an AI-written personalized plan to cut unnecessary spending, and lets the user chat conversationally with an AI assistant about their own data. The frontend uses a **dark, cinematic, "liquid glass" visual style** with tactile, maximalist UI details (glow, depth, motion) — see Section 2. All AI calls go through the **OpenRouter API using free-tier models only** (no paid usage) — and per the design philosophy in Section 3.2, the entire behavioral-intelligence layer in Section 8 is **100% deterministic, zero LLM calls**, so it never competes with the 50-request/day budget. This is a **single-user app with no authentication/login** — it runs locally for one person. The data model has no `user_id` anywhere; this is a known architectural boundary — if multi-user support is ever needed, every table requires a migration and every query needs a user scope filter.

---

## 1. Tech Stack

- **Frontend:** Next.js 14+ (App Router, TypeScript), Tailwind CSS (layout/spacing utilities) supplemented by a custom `globals.css` for the glass/glow/motion system (Tailwind utilities alone can't express the layered backdrop-filter + box-shadow recipes — see Section 2), shadcn/ui components (restyled to match the dark glass theme, not used with default styling), **Recharts as the primary charting library** (bar/line/area/pie/radar/composed charts) plus a small custom SVG layer for the calendar heatmap, Sankey flow diagram, and goal-collision Gantt timeline (Recharts doesn't support these natively — budget extra implementation time for charts #13/#15/#24/#28; consider `d3-sankey` for the Sankey rather than building from scratch), lucide-react (icons), react-dropzone (upload).
- **Backend:** FastAPI (Python 3.11+), SQLAlchemy ORM, **Alembic** (database migrations — required from day one, see Section 14 Phase 1), Pydantic v2 / pydantic-settings, SQLite (file-based DB — no Postgres needed for single-user local app) with **WAL mode enabled** (`PRAGMA journal_mode=WAL` set on every connection in `database.py` to prevent write-lock contention between background processing tasks and active UI queries), uvicorn. No new heavy dependencies for Section 8's analytics — trend slopes (lifestyle creep) use plain-Python least-squares (`slope = cov(x,y)/var(x)`, no numpy required).
- **AI provider:** OpenRouter (`https://openrouter.ai/api/v1/chat/completions`, OpenAI-compatible). **Free models only.**
- **Document parsing:** `pdfplumber` + `pymupdf` (fitz) for PDFs, `pandas` + `openpyxl` for CSV/Excel, `Pillow` + `pillow-heif` for image normalization. Note: `pillow-heif` requires a system-level library — `brew install libheif` on macOS, `sudo apt install libheif-dev` on Ubuntu. Add a startup check that attempts to import `pillow_heif` and logs a clear warning (not a crash) if the system library is missing.
- **File validation:** `python-magic` — validate MIME type against actual file bytes (not just extension) at upload time. Prevents misnamed files from reaching parsers.
- **Fuzzy matching:** `rapidfuzz` — reused across three features with **different thresholds per feature** (higher stakes → more conservative threshold): recurring-merchant grouping (6.2, threshold ≈85), restaurant-name grouping (6.6, threshold ≈90 — can be more aggressive since false positives are low-stakes), and UPI/merchant identity merging (8.11, threshold ≈80 — more conservative since a wrong merge mixes different people's finances). These thresholds are named constants, not magic numbers.
- **Indian festival calendar:** `holidays` (PyPI package — `pip install holidays`) for programmatic Indian public holiday dates. Used by seasonal-spike detection (8.6) instead of a static month-range lookup, so Diwali/Holi dates shift correctly year over year with the lunar calendar.
- **Locale:** currency **INR (₹)**, locale `en-IN` (Indian digit grouping — lakhs/crores style, e.g. `₹1,24,500`, not `₹124,500`). Use `Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })` everywhere a money value is rendered in the frontend — never hand-roll formatting.
- **Run mode:** Local development only — `npm run dev` (frontend, port 3000) + `uvicorn` (backend, port 8000). No Docker, no cloud deployment for v1.

---

## 2. Visual Design System — "tactile cinematic glass" (locked direction)

The two mockup files in this folder are the source of truth — `SpendLens_Design_Mockup_v2.html` is the **approved, locked-in** direction (the first mockup was deliberately pushed further into bolder glow/depth/motion per explicit design review; both now display amounts in ₹). Implement the real frontend to visually match `v2`, translated into reusable React components + Tailwind + a shared `globals.css`. Do not soften the effect — bigger glow, deeper shadow, and visible motion are intentional, not bugs.

### 2.1 Core look
- **Background:** near-black canvas (`radial-gradient(ellipse at 50% 0%, #11131e 0%, #07080d 55%, #020203 100%)`), with 3–4 large, heavily blurred (`blur(120px)`), low-opacity (.2–.42) color "glow" blobs fixed behind the content (purple `#b79bff`, teal `#26e6c0`, coral `#ff9a63`, amber `#ffc862`). These create the cinematic ambient lighting — never use flat solid backgrounds.
- **Grain:** a fixed, full-bleed `mix-blend-mode: overlay` layer at ~6% opacity using an inline SVG `feTurbulence` data-URI (see mockup `<style>` for the exact data-URI) for filmic texture.
- **Glass cards (`.glass`):** `background: linear-gradient(150deg, rgba(255,255,255,.11), rgba(255,255,255,.02))`, `backdrop-filter: blur(34px) saturate(180%)`, `border: 1px solid rgba(255,255,255,.16)`, `border-radius: 26px` (use `18px` for small chips, `30px` for pills), `box-shadow: 0 32px 80px -22px rgba(0,0,0,.75), inset 0 1px 0 rgba(255,255,255,.18), inset 0 -1px 0 rgba(0,0,0,.3)`, plus a `::before` top specular highlight (`1px` gradient line, transparent → `rgba(255,255,255,.75)` → transparent, inset from the edges).
- **Typography:** `Space Grotesk` (500/600/700, via Google Fonts) for all numerals, big stats, and headings — make sure the ₹ glyph renders cleanly in this font (verify in-browser; fall back to system sans for the symbol only if it looks broken); `Inter` (400/500/600/700) for body/labels. Hero numbers get a soft matching `text-shadow` glow (e.g. `0 0 28px rgba(183,155,255,.45)`).
- **Color-coded status:** teal = on track, amber = caution, red (with an animated `pulseGlow` keyframe on its ring/bar) = over, purple = flagged/subscription. Use the same 7 colors throughout (purple/teal/coral/amber/red/blue/green) — don't introduce new ones per page; charts in Section 7 reuse this exact palette so the whole app feels like one system, not a patchwork of default chart-library colors.
- **Motion (tactile maximalism, not subtlety):** budget progress bars get a slow looping gradient `shimmer` animation (3.5s linear); over-budget rings/badges get a `pulseGlow` animation (1.8s ease-in-out, alternating glow intensity); cards lift slightly on hover (`translateY(-3px)`); buttons have a raised gradient bevel that depresses on `:active` (`translateY(1px) scale(.98)` with reduced shadow) and lifts on `:hover`.
- **Components to build once, reuse everywhere:** `GlassCard`, `GlowBackground` (the fixed blob layer, mounted once in the root layout), `ProgressRing` (SVG, glow filter, optional `pulse` prop), `TactileButton`, `StatusPill`, plus the chart primitives in Section 7.2.

### 2.2 Implementation note for Claude Code
Port the exact CSS values from `SpendLens_Design_Mockup_v2.html` into `frontend/app/globals.css` as the named classes above, then build components that compose them. Keep Tailwind for spacing/grid/flex layout; keep the glass/glow/motion visual language in plain CSS classes since Tailwind's default config can't express multi-layer `box-shadow` + `backdrop-filter` + keyframe combinations cleanly. The mockups only show a 5-item nav (Overview/Budget/Transactions/Subscriptions/Savings plan) since they exist purely to lock the visual language — the real app's sidebar nav has more items (Section 10): add **Insights**, **Goals**, and **Settings** in the same `.glass` nav style.

---

## 3. AI / OpenRouter Integration

### 3.1 Model choice (researched live from openrouter.ai, June 2026)

Use **one model for everything** — extraction/OCR (text input AND image input), categorization, budget suggestions, recurring-group labeling, savings-plan generation, and chat — to keep the integration as simple as possible (single client wrapper, single prompt-formatting path, no task-based model switching).

**Default model:** `google/gemma-4-31b-it:free`
- Free ($0/M input, $0/M output), 256K context, **multimodal (accepts text AND image input)**, native function calling, strong on document understanding/OCR and general reasoning. Because it accepts images directly, it is also used as the OCR engine for photographed/scanned receipts and bills — **no separate OCR library (e.g. Tesseract) is needed.**

**Configurable fallback:** expose two env vars — `OPENROUTER_MODEL` (primary, default `google/gemma-4-31b-it:free`) and `OPENROUTER_FALLBACK_MODEL` (fallback, default `openai/gpt-oss-120b:free`). In `openrouter_client.py`, if the primary model returns HTTP 503 or `model_unavailable`, automatically retry the same request with the fallback model before counting it as a failure. `openrouter/free` (OpenRouter's auto-router) is documented as a last-resort option but not used as a default — its non-deterministic model selection makes JSON output format less reliable.

All LLM JSON responses must be validated against a Pydantic schema **immediately after** `json_repair.py` processes them. Raise a structured `LLMResponseValidationError` (with the raw response attached) when schema validation fails — never silently drop or partially use a malformed LLM response.

### 3.2 Rate limits — design around this explicitly

OpenRouter free (`:free`) models are capped at **20 requests/minute** and **50 requests/day** (rises to 1000/day only if the account has purchased $10+ in credits — assume the 50/day cap by default). Failed requests still count against the quota. This hard constraint shapes the architecture:

- **Never call the LLM once per transaction.** Batch aggressively: one extraction call per document (or per PDF page for scanned PDFs), one categorization call per batch of up to ~100 transactions.
- **Skip the LLM entirely when deterministic parsing works.** CSV/Excel files with recognizable headers (Date, Description, Amount, etc.) should be parsed with pandas directly — zero LLM calls. Only fall back to an LLM call to infer column mapping if header auto-detection fails.
- **Skip the LLM for "obvious" recurring groups, and never use it for the restaurant/merchant analytics in Section 6.6, any chart in Section 7, or any feature in Section 8 — all of those are pure SQL aggregation / arithmetic.** Only send ambiguous recurring-candidate clusters to the LLM for confirmation (see Section 6.2); clear-cut groups (3+ occurrences, tight amount/interval variance) are auto-confirmed by the heuristic alone.
- **Budget threshold warnings are pure arithmetic, never an LLM call.** Comparing actual spend to a budget number and a percentage threshold is simple math — reserve the model for the on-demand "explain why" and monthly recap narratives only (Section 6.4).
- **Cache everything.** Store every LLM result in the database. Never re-call the LLM for data that's already been extracted/categorized — only call again on new uploads or explicit user actions ("Regenerate Plan", "Suggest my budget", "Explain this category", a new chat message).
- **Retry/backoff wrapper:** all OpenRouter calls go through a shared client (`services/openrouter_client.py`) that retries on HTTP 429 with exponential backoff (respecting a `Retry-After` header if present), max 3 attempts, then marks the parent operation (document processing / plan generation / budget suggestion) as `failed` with a clear user-facing error rather than crashing.
- **Robust JSON parsing:** LLMs sometimes wrap JSON in ` ```json ` fences or add stray commentary. Implement a helper that strips code fences, locates the first `{`/`[` through the matching last `}`/`]`, and attempts `json.loads`; if that fails, make one retry call asking the model to "return ONLY valid JSON, no commentary" before giving up and surfacing an error.

### 3.3 Exact prompt templates

Implement these as string constants/templates in `backend/app/prompts/`. Use them verbatim (fill in the `{...}` placeholders). These six prompts are the **only** LLM calls in the entire app — everything in Section 8 is deterministic and needs no new prompt.

**`EXTRACTION_PROMPT`** (used for PDF/CSV raw text, and as the text portion of multimodal image calls):
```
You are a financial document parsing engine for an app called SpendLens, built for a user in India.
You will be given the raw content of a financial document (bank statement, receipt, bill, or order screenshot/email from a food-delivery app). Extract every individual transaction you can find.

Return ONLY a JSON array (no markdown fences, no commentary). Each element must have exactly these fields:
- "date": string, ISO format YYYY-MM-DD. If only a partial date is present, infer the year from context; if impossible, use null.
- "time": string in 24-hour "HH:MM" format if the document shows a specific time for the transaction (common in food-delivery order screenshots/emails), otherwise null. Do not guess a time if none is shown.
- "description": string, the merchant or payee name as it appears, cleaned of extra whitespace AND cleaned of Indian bank/UPI narration noise — strip transaction reference numbers, "UPI-", "POS", "NEFT/IMPS/RRN" codes, and raw VPA handles (e.g. "swiggy.xyz@icici") down to the human-readable merchant name (e.g. "Swiggy").
- "merchant_detail": string or null. If the document itself shows a specific sub-merchant or restaurant name distinct from the payment platform (e.g. a Swiggy/Zomato order receipt or screenshot showing "Burger King" or "Meghana Foods"), extract that specific name here. Leave null when the document only shows the platform name with no further detail (e.g. a bank statement line that just says "SWIGGY").
- "amount": number. Use a negative value for money leaving the account (purchases, fees, payments) and a positive value for money entering the account (deposits, refunds, income).
- "currency": string, ISO 4217 currency code. Default to "INR" unless the document clearly states a different currency (e.g. a foreign travel charge).
- "balance_after": number or null. If the document shows a running account balance after this specific transaction (common in Indian bank statement exports), extract it here; otherwise null.

If the document is not a financial document or contains no transactions, return an empty array [].

Document content:
{content}
```
For image input, send this same instruction text as the text content block of a multimodal message, with the image attached as a base64 `image_url` content block (normalize to JPEG, **max 1000px on the longest side** before encoding — 1000px provides sufficient OCR quality while keeping token cost and payload size controlled; 2000px is unnecessarily large for text extraction).

**`CATEGORIZATION_PROMPT`** (batched, up to ~100 transactions per call):
```
You are a spending categorization engine. Classify each transaction below into exactly one of these categories:
Groceries, Dining & Restaurants, Online Food Delivery (Swiggy, Zomato, etc.), Transportation & Gas, Subscriptions & Memberships, Utilities & Bills, Rent/Mortgage & Housing, Entertainment & Leisure, Shopping & Retail, Healthcare & Wellness, Travel, Personal Care, Education, Income, Transfers & Payments, Fees & Charges, Other.

Note the distinction: "Dining & Restaurants" is for in-person dine-out/card payments at a restaurant. "Online Food Delivery (Swiggy, Zomato, etc.)" is for orders placed through a food-delivery app/aggregator, even when the underlying restaurant name is known.

Return ONLY a JSON array, one object per transaction, in the same order as given, each with:
- "id": the transaction id provided
- "category": one of the categories listed above (exact spelling)
- "confidence": number between 0 and 1

Transactions:
{transactions_json}
```

**`BUDGET_SUGGESTION_PROMPT`** (drives the AI-assisted budget setup wizard, Section 6.4):
```
You are a budgeting assistant inside an app called SpendLens, built for a user in India (all amounts in INR/₹). Based on the user's actual spending history below, propose a realistic starting monthly budget for each category. Favor amounts close to their recent actual average, rounded to sensible round numbers (nearest ₹50 or ₹100), with small intentional reductions (5-15%) only for clearly discretionary categories (e.g. Dining & Restaurants, Online Food Delivery, Entertainment, Shopping) — do not cut essential categories like Rent/Mortgage, Utilities, or Healthcare.

Return ONLY a JSON array, one object per category:
- "category": string (must match one of the existing category names)
- "suggested_monthly_budget": number (INR)
- "rationale": short one-sentence reason

Spending history (per category, last {n} months of actuals, INR):
{history_json}
```

**`BUDGET_EXPLAIN_PROMPT`** (on-demand "why" explanation for a single category, never called automatically):
```
You are SpendLens's budgeting assistant. Explain in 1-3 concise sentences why the "{category}" category is at {pct_used}% of its ₹{budget_amount} budget for {period}, using only the transactions listed below. Reference specific merchants/amounts (in ₹) where useful. Do not invent transactions not listed.

Transactions in this category this period:
{transactions_json}
```

**`RECURRING_LABEL_PROMPT`** (only for ambiguous heuristic clusters, see 6.2):
```
You are reviewing groups of transactions that were heuristically detected as possibly recurring (similar merchant name, similar amount, regular interval). For each group below, confirm whether it represents a genuine recurring subscription/bill, and if so suggest a clean human-readable name.

Return ONLY a JSON array with one object per group:
- "group_id": the id provided
- "is_recurring": boolean
- "label": a clean name (e.g. "Netflix", "Gym Membership") or null if not recurring
- "frequency": one of "weekly", "monthly", "yearly", "irregular"

Groups:
{groups_json}
```

**`SAVINGS_PLAN_PROMPT`** (the core "AI savings plan" feature — budget-aware):
```
You are a supportive, practical personal financial advisor inside an app called SpendLens, built for a user in India. All amounts are in INR (₹). You are given a summary of the user's categorized spending for a period, their detected recurring subscriptions, and (if available) their monthly budget targets for that period.

Produce a personalized plan to reduce unnecessary spending. Return ONLY valid JSON with this exact shape:
{
  "summary": "2-4 sentence plain-language overview of their spending health this period.",
  "recommendations": [
    {
      "category": "string",
      "action": "short imperative action, e.g. 'Cancel unused Zomato Gold membership'",
      "rationale": "why this was flagged",
      "estimated_monthly_savings": number
    }
  ],
  "suggested_monthly_budget": [
    { "category": "string", "current_spend": number, "suggested_budget": number }
  ],
  "budget_recap": [
    { "category": "string", "budgeted": number, "actual": number, "variance": number, "note": "short explanation of any notable variance" }
  ],
  "projected_total_monthly_savings": number,
  "closing_note": "one encouraging, specific sentence"
}

All numbers are INR. Be specific and reference actual merchant names and amounts from the data. Do not invent transactions that are not in the data. Prioritize the highest-impact, most realistic cuts first (aim for 3-7 recommendations). If no budget targets are provided below, return an empty array for "budget_recap".

Spending data:
{spending_summary_json}

Detected recurring subscriptions:
{recurring_json}

Budget targets for this period (if available):
{budget_targets_json}
```
Optionally enrich `{spending_summary_json}` with one-line flags pulled from Section 8 (e.g. "lifestyle_creep_flagged: true", "upcoming_seasonal_spike: Diwali, ~₹14,000, in 3 months") so the narrative `summary` can reference them — this is additive context, not a schema change, and costs zero extra LLM calls since it's folded into the existing plan-generation call.

**`CHAT_SYSTEM_PROMPT`**:
```
You are SpendLens's financial assistant. All amounts in the data and in your answers are in INR (₹). Answer the user's question using ONLY the transaction data and summaries provided below as context. Be concise, concrete, and cite real numbers/merchants from the data. If the answer cannot be determined from the provided data, say so clearly instead of guessing.

Context:
{relevant_data_summary}
```
For chat context, do not dump the entire transaction history into every call. Build a lightweight relevance filter: if the question mentions a date range/month, filter to that range; if it mentions a category or merchant, filter to that; otherwise default to a summarized view (totals by category for the last 3 months + the latest savings plan summary + current budget status + any active Section 8 flags such as a lifestyle-creep warning or an upcoming cash-flow tight date) rather than raw rows, to keep prompts small and fast. **Hard limits on chat context: include at most the last 10 conversation turns from `ChatMessage`, and cap the `{relevant_data_summary}` block at ~2,000 tokens** — enforce this with a character-count gate before building the prompt. Add `Cache-Control: stale-while-revalidate` on the `GET /api/v1/chat/history` response to avoid refetching on every page navigation.

---

## 4. Data Model (SQLAlchemy / SQLite)

**`Document`**
`id (PK)`, `original_filename`, `file_type` (`pdf|image|csv|xlsx`), `stored_path` (original file kept on disk), `upload_timestamp`, `processing_status` (`pending|processing|done|failed`), `error_message` (nullable), `raw_extracted_text` (nullable, debug use).

**`Category`** — seed table with the fixed list from `CATEGORIZATION_PROMPT` above (including **"Online Food Delivery (Swiggy, Zomato, etc.)"**), plus:
- `id` (PK)
- `name` — full display name used in LLM prompts (e.g. `"Online Food Delivery (Swiggy, Zomato, etc.)"`)
- `slug` — URL-safe snake_case identifier used in API routes and frontend code (e.g. `"online_food_delivery"`)
- `short_label` — concise label for chart axes and pills where space is limited (e.g. `"Food Delivery"`)
- `type` (`expense|income`)

Always reference categories by `id` in foreign keys. Use `slug` in API params/responses (never the full name in URLs). Use `short_label` in charts and pills. Use `name` only in LLM prompts.

**`Transaction`**
`id (PK)`, `document_id (FK)`, `date`, `transaction_time` (nullable string `"HH:MM"`, populated when the source document shows it — powers the timing heatmap, 8.3), `description`, `merchant_detail` (nullable string — sub-merchant/restaurant name when the source document reveals it), `merchant_identity_id` (nullable FK to `MerchantIdentity`, 8.11), `amount` (negative=expense, positive=income, integer paise), `amount_inr` (nullable integer paise — for non-INR transactions, store the INR equivalent at time of import if an exchange rate is available; null otherwise), `balance_after` (nullable integer paise — running balance if the source document showed one, powers the cash-flow forecast starting point, 8.4), `currency` (default `INR`), `category_id (FK, nullable)`, `is_recurring` (bool), `recurring_group_id (FK, nullable)`, `mood_tag` (nullable enum string: `happy|stressed|bored|necessary|regret`, 8.10), `confidence_score` (float, from extraction/categorization), `created_at`, `updated_at`. Must support manual user edits (date/description/merchant_detail/amount/category/mood_tag) after AI extraction.

**Foreign currency policy (v1):** transactions where `currency != 'INR'` and `amount_inr IS NULL` are stored but **excluded from all INR aggregations** (dashboard totals, budget tracking, savings plan). The UI flags these rows in the transaction table with a "Foreign currency — excluded from totals" badge. This prevents silently wrong sums. Do not attempt currency conversion at import time unless a free exchange-rate API call is feasible; if added later, populate `amount_inr` and re-include the row in aggregations.

**`RecurringGroup`**
`id (PK)`, `merchant_normalized_name`, `label` (human-readable, e.g. "Netflix"), `average_amount`, `frequency` (`weekly|monthly|yearly|irregular`), `first_seen_date`, `last_seen_date`, `status` (`active|cancel_candidate|cancelled|ignored`). Price drift (8.1), overlap clustering (8.13), and renegotiation candidacy (8.14) are all computed on the fly from this table joined with its member transactions — no extra stored columns needed.

**`BudgetGoal`** (one row per category per period)
`id (PK)`, `category_id (FK)`, `period` (string, `YYYY-MM`), `base_amount` (the target the user approved/edited for this period), `rollover_in` (amount carried in from the prior period, see Section 6.4 rollover rule — always ≥ 0), `effective_amount` (`base_amount + rollover_in`, computed and stored when the period row is created), `warning_threshold_pct` (per-category customizable, default `80`), `created_at`, `updated_at`. The overall monthly budget is **derived**, never stored independently: `overall_effective = SUM(effective_amount)` and `overall_actual = SUM(actual per category)` across all `BudgetGoal` rows for the period.

**`SavingsPlan`**
`id (PK)`, `generated_at`, `period_start`, `period_end`, `total_income`, `total_expenses`, `summary_text`, `recommendations` (JSON column), `suggested_monthly_budget` (JSON column), `budget_recap` (JSON column), `projected_total_monthly_savings`, `raw_llm_response` (debug use).

**`ChatMessage`**
`id (PK)`, `role` (`user|assistant`), `content`, `created_at`. Single-user app — no session/user FK needed for v1.

**`SavingsGoal`** (new, 8.6/8.9 — covers both regular goals and seasonal sinking funds)
`id (PK)`, `name`, `goal_type` (`general|seasonal_fund`), `target_amount` (integer paise), `target_date` (nullable date — **must not be null for goal-collision math**; validate this at the API layer: a goal without a `target_date` can be created but is excluded from collision checks), `monthly_contribution` (integer paise — user-set or accepted from a system suggestion), `saved_so_far` (integer paise, **user-edited only** — this app has no live bank balance feed, so it is intentionally a manual planning figure, not an auto-tracked ledger; the UI must label it clearly as "amount you've set aside," not "balance"; **API must validate: `0 ≤ saved_so_far ≤ target_amount`**), `linked_seasonal_label` (nullable string, e.g. `"Diwali 2026"`, only for `seasonal_fund` goals), `status` (`active|completed|paused`), `created_at`, `updated_at`.

**`MerchantIdentity`** (new, 8.11)
`id (PK)`, `canonical_name`, `alias_descriptions` (JSON array of raw `Transaction.description` strings merged under this identity), `created_at`. `Transaction.merchant_identity_id` links member rows once a merge is confirmed.

**`AppSettings`** (new — singleton row, `id` always `1`, holds every user-tunable default referenced in Section 8)
`id (PK, always 1)`, `current_balance_override` (nullable integer paise — manual entry used by the cash-flow forecast when no `balance_after` has been extracted yet), `current_balance_as_of` (nullable date), `safety_buffer_amount` (integer paise, default `₹2,000`), `home_meal_cost_estimate` (integer paise, default `₹70`/meal), `roundup_unit` (integer rupees, one of `10|50|100`, default `50`), `rollover_cap_multiplier` (float, default `1.0` — the rollover cap is `base_amount × rollover_cap_multiplier`; a value of `1.0` means surplus is capped at 100% of base, preventing one quiet month from doubling a budget indefinitely; user-editable via Settings), `discretionary_category_ids` (JSON array of `Category.id`, defaults to Dining & Restaurants, Online Food Delivery, Entertainment & Leisure, Shopping & Retail), `mood_prompt_threshold_multiplier` (float, default `2.0` — prompt for a mood tag when a transaction exceeds this multiple of that category's trailing 3-month average), `updated_at`.

All `amount`/`base_amount`/`rollover_in`/`effective_amount`/`target_amount`/`saved_so_far`/balance fields are stored as integer **paise** (not float) to avoid floating-point rounding drift on currency math — convert to ₹ only at the API boundary.

---

## 5. Document Ingestion Pipeline

**File validation (before any parsing):** In the upload endpoint, validate every file using `python-magic` to confirm the MIME type matches the declared extension. Reject with HTTP 400 if the magic bytes don't match. This prevents misnamed files (e.g. an executable renamed to `.pdf`) from reaching parsers.

Dispatch by file extension in `services/document_parser.py`:

**PDF (`pdf_parser.py`):**
1. Extract text per page with `pdfplumber`/`pymupdf`.
2. If extracted text exceeds a minimal threshold (e.g. >50 characters per page) → it's a digital/text PDF → feed the full extracted text straight into `EXTRACTION_PROMPT` as one text-only LLM call (cheapest path).
3. If extracted text is empty/near-empty (scanned PDF) → check the page count first. If pages > `MAX_SCANNED_PDF_PAGES` (default 10, named constant), **do not immediately process** — return a warning to the caller: `{"warning": "scanned_pdf_page_limit", "pages": N, "max": 10, "estimated_calls": N}`. The upload endpoint surfaces this to the UI so the user can confirm before consuming N of their 50 daily LLM calls. If confirmed, render each page to an image at ~150 DPI (not 200 — lower DPI reduces image size without losing legibility for bank statement text) with `pymupdf`, downscale to max 1000px on the longest side, and route each page image through the multimodal model with `EXTRACTION_PROMPT` (one call per page).

**Image — receipts/bills/food-delivery order screenshots (`image_parser.py`):**
1. Normalize: convert HEIC→JPEG (`pillow-heif`), downscale to **max 1000px on the longest side** (sufficient for OCR; 2000px is unnecessarily large and inflates token cost), re-encode as JPEG at quality 85, base64-encode.
2. Send one multimodal call: `EXTRACTION_PROMPT` text + base64 image content block. Screenshots of Swiggy/Zomato order confirmations are a first-class input here — this is the main path that populates `merchant_detail` (the actual restaurant name) and `time` (order timestamp, feeds the timing heatmap), since bank-statement text usually can't supply either.

**CSV/Excel (`spreadsheet_parser.py`):**
1. Load with `pandas`.
2. Auto-detect columns by case-insensitive partial header match against common bank export names (date: "date", "posting date", "txn date"; description: "description", "memo", "payee", "narration", "particulars" — the last two are common headers in Indian bank exports; amount: "amount", "debit", "credit", "withdrawal", "deposit"; balance: "balance", "closing balance", "running balance" — map straight into `Transaction.balance_after` when present, this is the cheapest source of cash-flow-forecast starting balances). If a clean single `amount` column isn't found but separate debit/credit-style columns exist, combine them (debit/withdrawal → negative, credit/deposit → positive).
3. If auto-detection fails, send a small sample (first 5 rows + headers) to the LLM with a one-off prompt asking it to map columns to `date`/`description`/`amount`/`currency`/`balance` — this is the **only** case where spreadsheet parsing uses an LLM call.

**Startup recovery:** On `app.startup`, query all `Document` rows with `processing_status = 'processing'`. These represent documents whose background task was lost due to a server restart. Reset them to `pending` and log a warning. The UI `/upload` page should show a "Stalled — click to retry" state for any document stuck in `processing` for more than 5 minutes.

After raw extraction (whichever path), every transaction batch flows into the same downstream pipeline: persist to `Transaction` table → batch categorization call(s) → recurring detection pass → restaurant/merchant aggregation refresh (Section 6.6) → mood-prompt eligibility check (8.10, just flags which new rows cross the threshold, doesn't call the LLM) — all deterministic, no LLM beyond the one categorization call. Update `Document.processing_status` at each stage; on any unrecoverable error set `failed` with `error_message`.

Processing is triggered via FastAPI `BackgroundTasks` immediately after upload (no Celery/Redis needed at this scale) — keeps the local-only setup simple per the "easiest approach" decision.

**Upload limits:** max 15MB per file, max 20 files per batch, allowed extensions `.pdf .jpg .jpeg .png .heic .csv .xlsx .xls` — reject anything else with a clear 400 error.

---

## 6. Core Features (backend logic)

### 6.1 Categorization & trend charts
Every extracted transaction gets a category via the batched `CATEGORIZATION_PROMPT` call (now including **Online Food Delivery (Swiggy, Zomato, etc.)** as a distinct category from Dining & Restaurants). The LLM returns `category` as the full display name (matching the prompt list); the backend maps this to `category_id` via the `Category.name` field before persisting. Backend exposes pre-aggregated summaries (`GET /api/v1/dashboard/summary`, `GET /api/v1/dashboard/trends`) grouped by month and by category so the frontend never has to aggregate raw rows. All aggregation endpoints exclude non-INR transactions where `amount_inr IS NULL` (see Section 4 foreign currency policy).

### 6.2 Recurring bills & subscription detection
In `services/recurring_detector.py`:
1. Normalize merchant names (lowercase, strip trailing store/reference numbers) and fuzzy-group with `rapidfuzz` token-sort-ratio at **threshold `RECURRING_FUZZY_THRESHOLD = 85`** (named constant).
2. Within each merchant group, sort by date, compute day-deltas between consecutive occurrences.
3. Auto-confirm as recurring (no LLM call) if: ≥3 occurrences, amount variance <10%, and interval clusters around 7±2 days (weekly), 28–31±3 days (monthly), or 350–380±10 days (yearly).
4. Send only ambiguous clusters (2 occurrences, or looser variance) to `RECURRING_LABEL_PROMPT` for a final LLM judgment + clean label.
5. Persist as `RecurringGroup` rows; link member transactions via `recurring_group_id`.

### 6.3 AI savings plan & goal tracking (the core feature)
`services/savings_planner.py` builds a spending summary (totals by category/month + recurring subscription list + current period's `BudgetGoal` targets + active Section 8 flags, if any), sends it through `SAVINGS_PLAN_PROMPT`, validates the JSON response against the `SavingsPlanLLMSchema` Pydantic model (after `json_repair`), and stores it as a `SavingsPlan` row. Triggered via `POST /api/v1/savings-plan/generate` (on-demand, e.g. after new uploads or user request) — never auto-regenerated silently, since it consumes precious rate-limit budget.

### 6.4 Monthly budget tracker (AI-assisted)
`services/budget_service.py` owns this feature end-to-end:

- **Granularity:** per-category budgets are the source of truth. The overall monthly budget is always the **sum** of category `effective_amount` values for the period — there is no independently-settable overall number, so the two views can never disagree.
- **AI-assisted setup:** the first time the user opens `/budget` (or whenever they click "Suggest my budget"), call `POST /api/v1/budget/suggest`, which feeds 1-3 months of historical per-category actuals into `BUDGET_SUGGESTION_PROMPT` and returns suggested amounts + a one-line rationale per category — without persisting anything. The user reviews this in a wizard UI, edits any number, and saves via `POST /api/v1/budget`, which writes `BudgetGoal` rows for the target period.
- **Rollover rule:** when a new period's `BudgetGoal` row is created (lazily, the first time that period is accessed), compute `rollover_in` from the **previous** period only: `variance = previous.effective_amount - previous.actual_spent`. If `variance > 0` (the user underspent), `rollover_in = min(variance, previous.base_amount × AppSettings.rollover_cap_multiplier)` — surplus carries forward as a bonus, capped by the configurable multiplier (default 1.0 = 100% of base). If `variance <= 0` (the user overspent or hit it exactly), `rollover_in = 0` — **a bad month never shrinks the next one.** `effective_amount = base_amount + rollover_in`.
- **Custom warning thresholds:** each `BudgetGoal` row has its own `warning_threshold_pct` (default 80, user-editable per category). Status is computed live, purely arithmetically: `pct_used = actual_spent / effective_amount * 100`; `ok` if below the threshold, `caution` if at/above the threshold but under 100%, `over` if ≥100%. This drives the ring/bar colors and the warning banners — **never an LLM call.**
- **AI explains the "why" on demand:** a dedicated lightweight endpoint, `GET /api/v1/budget/explain/{category_slug}?period=YYYY-MM`, calls `BUDGET_EXPLAIN_PROMPT` with just that category's transactions for that period. Only triggered when the user clicks an explicit "Explain" affordance on a category row — never prefetched or polled.
- **Monthly recap:** surfaces in two places from one source of truth (`SavingsPlan.budget_recap`): a short teaser on `/budget` ("This month: 2 categories over, 3 under — view full breakdown") and the full `budget_recap` table on `/savings-plan`. No separate recap-generation call is needed — it's produced as part of the existing savings-plan generation in 6.3.

### 6.5 Conversational chat about your data
`services/chat_service.py` builds a lightweight relevant-context summary (see prompt note in 3.3 — max 10 turns of history, max ~2K tokens for data context, including current budget status, restaurant-spend highlights, and active Section 8 flags), calls the model with `CHAT_SYSTEM_PROMPT` + conversation history + new user message, validates the response is non-empty, persists both the user message and assistant reply to `ChatMessage`.

### 6.6 Restaurant & food-delivery analytics (deterministic — no LLM)
`services/restaurant_analytics.py` powers the Swiggy/Zomato-focused insight requested for SpendLens: which restaurants you order from most, and how much you spend per restaurant and in total.

- **The real-world parsing nuance, handled explicitly:** Indian bank/UPI statement lines for food-delivery orders almost always show only the platform name ("SWIGGY", "ZOMATO") — the underlying restaurant is invisible to the bank. The actual restaurant name is only available when the user uploads the richer source document: a Swiggy/Zomato order-confirmation screenshot, emailed invoice, or in-app receipt PDF, which the vision-capable model reads and stores in `Transaction.merchant_detail` (Section 3.3/4). The UI should make this clear with an empty-state nudge ("Upload your Swiggy/Zomato order screenshots or emailed invoices to unlock restaurant-level breakdowns — bank statements alone only show the platform name").
- **Entity resolution:** for all `Transaction` rows in the **Online Food Delivery (Swiggy, Zomato, etc.)** category, group by `COALESCE(merchant_detail, description)`, then fuzzy-merge near-duplicate names with `rapidfuzz` at **`RESTAURANT_FUZZY_THRESHOLD = 90`** (named constant, distinct from recurring detection — can be more aggressive since false positives here are just visual groupings, not financial calculations). Handles "Burger King" vs "Burger King - Koramangala" vs "BURGERKING" into one restaurant entity. Rows with no `merchant_detail` fall back to grouping under the platform itself ("Swiggy — restaurant unspecified").
- **Aggregations exposed via `GET /api/v1/insights/restaurants`:**
  - order count per restaurant (drives the "most-ordered-from" bar chart),
  - total lifetime spend per restaurant,
  - monthly spend per restaurant (time-bucketed, for the per-restaurant trend view),
  - average order value per restaurant.
- All of this is plain SQL `GROUP BY` + aggregation — zero LLM calls, refreshed automatically whenever new food-delivery transactions are categorized. Also the data backbone for 8.12 (cost-per-meal reality check).

---

## 7. Analytics & Visualization — the full chart catalog

This is the data-density backbone of the app: "every small metric" gets a visual. Every chart reuses the Section 2 color palette and glass-card framing — never default chart-library styling.

### 7.1 Chart catalog

| # | Chart | Type | Data | Page |
|---|---|---|---|---|
| 1 | Spend by category (this period) | Donut/pie | category totals, current month | Dashboard |
| 2 | Monthly spend trend | Area/line | total spend per month, 6–12 mo | Dashboard |
| 3 | Income vs. expense vs. net | Grouped bar | per month | Dashboard |
| 4 | Savings rate over time | Line | (income − expense) / income, per month | Dashboard / Insights |
| 5 | Budget vs. actual per category | Horizontal bar + ring | `BudgetGoal.effective_amount` vs. actual | Budget |
| 6 | Rollover history per category | Multi-month bar | `BudgetGoal.rollover_in` over time | Budget |
| 7 | Category spend over time (stacked) | Stacked bar | monthly totals per category | Insights |
| 8 | Top merchants by total spend | Horizontal bar | top 10 merchants, all categories | Insights |
| 9 | Most-ordered-from restaurants | Bar | order count per restaurant (Swiggy/Zomato) | Insights |
| 10 | Monthly spend per restaurant | Grouped/line | per-restaurant totals by month | Insights |
| 11 | Total lifetime spend per restaurant | Bar | total ₹ per restaurant | Insights |
| 12 | Transaction amount histogram | Histogram | bucketed amount distribution, per category | Insights |
| 13 | Daily spend heatmap | Calendar heatmap (custom SVG) | daily totals, intensity-shaded | Insights |
| 14 | Spend by day-of-week / hour-of-day | Heatmap | `transaction_time` where available, else day-of-week only (8.3) | Insights |
| 15 | Income → category → savings flow | Sankey (custom SVG — use `d3-sankey` for node positioning) | period totals | Insights |
| 16 | Recurring vs. one-off spend over time | Stacked bar | monthly split | Subscriptions / Insights |
| 17 | Subscription cost comparison | Horizontal bar | monthly cost per `RecurringGroup` | Subscriptions |
| 18 | This month vs. last month, by category | Radar or grouped bar | category totals, two periods | Insights |
| 19 | Lifestyle-creep trendline | Dual line + slopes | trailing 6-mo spend vs. income (8.1) | Insights |
| 20 | Price drift per subscription | Line/sparkline | amount per occurrence, per `RecurringGroup` (8.2) | Subscriptions |
| 21 | 30-day cash-flow forecast | Area/line | projected daily balance (8.4) | Insights |
| 22 | Seasonal spending spikes | Bar (by year/festival) | historical spike magnitude (8.6) | Insights |
| 23 | What-if savings projection | Line | hypothetical cut, with optional "invest it" toggle (8.5) | Insights / Savings Plan |
| 24 | No-spend streak calendar | Calendar heatmap variant | discretionary-free days (8.7) | Insights |
| 25 | Round-up savings accumulation | Area | hypothetical round-up pot over time (8.8) | Insights |
| 26 | Mood vs. average spend | Bar | avg/total amount per mood tag (8.10) | Insights |
| 27 | Cost-per-meal comparison | Bar | avg delivery order vs. home-cooked estimate (8.12) | Insights |
| 28 | Goal collision timeline | Gantt-style (custom SVG — guard against null `target_date`: goals without a target date render as open-ended bars with no deadline marker) | active goals vs. target dates (8.9) | Goals |
| 29 | Subscription overlap clusters | Grouped bar/list | clustered redundant subscriptions (8.13) | Subscriptions |

Items 9–11 directly answer the original request for "a bar graph of the restaurants I ordered food most number of times, and my monthly and total spending in that particular restaurant," backed by `GET /api/v1/insights/restaurants` (Section 6.6). Items 19–29 are the deep-feature set from Section 8.

### 7.2 Implementation note
Build a small set of reusable chart wrapper components (`BarChartCard`, `PieChartCard`, `HistogramCard`, `HeatmapCard`, `SankeyCard`, `GanttCard`) that wrap Recharts (or custom SVG/d3-sankey for items 13/15/24/28) with the shared glass-card frame, palette, fonts, and tooltip styling, so adding a new chart later is a one-line composition, not new styling work. The `/insights` page (Section 10) houses the bulk of this catalog; charts 1–6, 16–17, 20, 28–29 live on their most relevant existing/new page as noted in the table. Charts #15 (Sankey) and #28 (Gantt) are significantly more complex than Recharts-based charts — allocate extra implementation time for each.

---

## 8. Deep behavioral & forecasting intelligence layer (locked in)

Everything in this section is **deterministic — zero LLM calls** (Section 3.2's design philosophy extends cleanly here: none of this needs a model, all of it is arithmetic/statistics/fuzzy-string-matching over data already in SQLite). Several sub-features introduce explicit, tunable defaults since the user didn't specify exact thresholds — each is flagged inline as an assumption, the same way the budget rollover cap was flagged in Section 6.4, and each should be a named constant in code, not a magic number.

### 8.1 Price-drift tracker
For each `RecurringGroup`, compare the average amount of its **first two** occurrences against its **most recent two**. Flag `price_drift_detected = true` if the increase exceeds **`PRICE_DRIFT_THRESHOLD = 0.07` (7%)** — distinct from, and tighter than, the 10% variance tolerance used for recurring *detection* in 6.2, since drift is about catching a smaller creeping change over time, not initial grouping. Exposed via `GET /api/v1/recurring/{id}/price-history`, which returns the full amount-over-time series for chart #20 plus the drift percentage and flag. Surfaced on `/subscriptions` as a small badge ("+9% since you started") per affected row.

### 8.2 (reserved — folded into 8.1 numbering above; see 8.13/8.14 for the other two subscription-intelligence features)

### 8.3 Spend timing heatmap
Purely a visualization over `Transaction.date` (day-of-week, always available) and `Transaction.transaction_time` (hour-of-day, only available when the source document showed a time — mainly food-delivery screenshots, per Section 5). `GET /api/v1/insights/timing` returns both dimensions; the frontend shows the day-of-week heatmap unconditionally and the hour-of-day heatmap only once enough timestamped rows exist (suggest a minimum of 15), otherwise shows an empty-state nudge to upload order screenshots for richer timing data.

### 8.4 Cash-flow weather forecast
`services/cashflow_forecast.py` projects a daily balance 30 days forward:
- **Starting balance**, in priority order: (1) the most recent `Transaction.balance_after` that isn't null, (2) `AppSettings.current_balance_override` + `current_balance_as_of`, (3) if neither exists, the feature shows a setup prompt instead of a forecast ("Enter your current balance in Settings, or upload a statement that includes a running balance, to enable this").
- **Projection:** walk forward day by day from the starting point, subtracting (a) any `RecurringGroup` with `status = active` whose next occurrence (computed from `frequency` + `last_seen_date`) falls within the window, using its `average_amount`, and (b) a flat daily discretionary burn rate = trailing 60-day average of non-recurring expense transactions ÷ 60.
- **Output:** `GET /api/v1/insights/cashflow-forecast` returns the 30-point projected-balance series (chart #21) plus the first date (if any) the projection dips below `AppSettings.safety_buffer_amount` (flagged "tight", amber) and the first date it dips below ₹0 (flagged "critical", red).

### 8.5 What-if simulator
Entirely client-side, no new endpoint — it operates on data the frontend already has from `GET /api/v1/dashboard/summary`. The user picks a category and a cut percentage via a slider; the UI computes `current_avg_monthly_spend_in_category × cut_pct` and projects cumulative savings at 3/6/12 months (simple multiplication, chart #23). An optional "invest it" toggle applies the standard future-value-of-a-series formula at a user-editable assumed annual return (default **7%**). The UI must display both of the following disclosures:
1. Beneath the return-rate input: *"Assumed annual return (illustrative only — not a guaranteed rate)"*
2. A persistent footer line on the simulator panel: *"This tool provides hypothetical projections for personal planning purposes only and does not constitute investment advice. Actual returns will vary."*

### 8.6 Festival/seasonal sinking fund
`services/trend_insights.py` uses the `holidays` Python library (`pip install holidays`) to calculate Indian public holidays dynamically per year — this correctly handles the lunar-calendar-dependent dates of Diwali, Holi, and other festivals that shift by weeks across October–November each year. Build a `FESTIVAL_WINDOWS` mapping: for each detected festival in the `holidays.India()` calendar, define a ±2-week spending window around the holiday date to capture pre-festival shopping (most spending precedes the actual date). Supplement with hardcoded windows for events not in the public-holiday calendar (wedding season Nov–Feb, Christmas/New Year) — store these as an editable constant `SUPPLEMENTAL_FESTIVAL_WINDOWS`. Detection: flag any month where total spend (or the combined Shopping + Travel + Dining + Online Food Delivery total) exceeds the trailing-12-month monthly average by more than **`SEASONAL_SPIKE_THRESHOLD = 0.50` (50%)** (assumption, tunable). Cross-reference the flagged period against the computed festival windows for a friendly label; unmatched spikes get a generic "Seasonal spending spike — {month} {year}" label. `GET /api/v1/insights/seasonal-spikes` returns the detected history (chart #22) plus a "Set up a sinking fund" call-to-action that pre-fills a `POST /api/v1/goals` call with `goal_type=seasonal_fund`, `target_amount` = average historical spike magnitude, `target_date` = the estimated next occurrence, and a suggested `monthly_contribution` = `target_amount ÷ months_until_target_date`.

### 8.7 No-spend streak tracker
Purely arithmetic over `Transaction` + `AppSettings.discretionary_category_ids`: a calendar day counts as "no-spend" if it has zero expense transactions in any discretionary category. `GET /api/v1/insights/no-spend-streak` returns the current streak, the longest streak on record, and a day-by-day boolean series for the calendar view (chart #24).

### 8.8 Round-up micro-savings simulator
For every expense transaction, compute a virtual round-up to the nearest `AppSettings.roundup_unit` (₹10/₹50/₹100, default ₹50) and sum it as a hypothetical pot — purely illustrative, **no real money moves**, label it clearly as such in the UI: *"Hypothetical savings — no real transfers occur."* `GET /api/v1/insights/roundup-savings?unit=` returns the running total plus a month-by-month accumulation series (chart #25).

### 8.9 Goal collision detector
Builds on `SavingsGoal` (Section 4). `GET /api/v1/goals/collision-check`:
- For each `active` goal **with a non-null `target_date`**, required monthly contribution to hit its `target_date` = `max(0, target_amount − saved_so_far) ÷ max(1, months_remaining)`.
- Available monthly surplus = trailing-3-month average of (total income − total expenses).
- If the sum of required contributions across all active goals exceeds available surplus, return `collision: true` plus, per goal, whether it's "on pace" or "behind," sorted by `target_date` so the nearest-term goals are flagged first (the implicit prioritization rule — earlier deadlines win when capacity is short — is an assumption worth surfacing to the user in the UI rather than silently deciding for them).
- Rendered as the Gantt-style timeline, chart #28, on the new `/goals` page: each goal is a horizontal bar from creation to `target_date`, with a second marker showing the projected completion date at the current `monthly_contribution` rate. Goals with null `target_date` render as open-ended bars with no deadline marker and are excluded from collision calculations.

### 8.10 Mood-tagged spending
`Transaction.mood_tag` (Section 4) is optional and user-set, never inferred by AI. The UI shows an inline one-tap prompt ("How do you feel about this one?" with five choices: Happy, Stressed, Bored, Necessary, Regret) only for transactions whose amount exceeds `AppSettings.mood_prompt_threshold_multiplier` (default 2.0×) times that category's trailing 3-month average — never for every transaction, to avoid being naggy. `GET /api/v1/insights/mood-spend` aggregates total/average spend per tag for chart #26. Editable anytime via the existing `PATCH /api/v1/transactions/{id}` (schema extended to accept `mood_tag`).

### 8.11 UPI identity merging
`services/merchant_identity.py` uses `rapidfuzz` at **`IDENTITY_FUZZY_THRESHOLD = 80`** (named constant — more conservative than recurring detection or restaurant grouping, because a wrong merge here combines two different people's spend across all categories, which is high-stakes and hard to undo), scoped across **all** categories. Because merging identities is higher-stakes than grouping restaurants (a wrong merge mixes two different people's spend), this is a **manual-confirm** flow, not automatic: `GET /api/v1/merchant-identities/suggestions` returns fuzzy-matched candidate groups for review; `POST /api/v1/merchant-identities/merge` persists a confirmed merge into `MerchantIdentity`, retroactively setting `merchant_identity_id` on member transactions. Once merged, trend charts and chat answers reference the canonical name instead of fragmenting across raw description variants.

### 8.12 Cost-per-meal reality check
Reuses the restaurant_analytics aggregates from 6.6: average food-delivery order cost = total Online Food Delivery spend ÷ order count. Compares that against `AppSettings.home_meal_cost_estimate` (default **₹70/meal**, user-editable in Settings — flagged assumption since actual home-cooking cost varies a lot by household). `GET /api/v1/insights/cost-per-meal` returns both figures plus "if you cooked N more times this month, you'd save ₹X" for a few values of N, rendered as chart #27 alongside the restaurant charts on `/insights`.

### 8.13 Subscription overlap detector
`services/subscription_intel.py` holds a static `SUBSCRIPTION_CLUSTERS` lookup grouping common Indian-market subscriptions by category (e.g. OTT/streaming: Netflix, Amazon Prime Video, Disney+ Hotstar, SonyLIV, Zee5, JioCinema; food-delivery loyalty: Swiggy One, Zomato Gold; music: Spotify, Apple Music, JioSaavn; cloud storage: Google One, iCloud+, Dropbox). Fuzzy-matches active `RecurringGroup.label` values against these lists using `RECURRING_FUZZY_THRESHOLD`; if 2+ active subscriptions land in the same cluster, `GET /api/v1/recurring/overlaps` flags it with the combined monthly cost. Surfaced as a banner on `/subscriptions` and chart #29.

### 8.14 Bill renegotiation nudges
Also in `services/subscription_intel.py`: for `RecurringGroup` rows whose member transactions are mostly categorized under Utilities & Bills, with `frequency` of `monthly` or `yearly`, where the amount hasn't moved more than **`RENEGOTIATION_AMOUNT_STABILITY = 0.02` (2%)** across all occurrences spanning **`RENEGOTIATION_MIN_MONTHS = 6`** months (both assumptions, tunable named constants), `GET /api/v1/recurring/renegotiation-candidates` flags it: "Your {label} bill has been ~₹{amount} for {n} months — worth checking for a better current-customer plan." Surfaced as a banner on `/subscriptions`.

---

## 9. Backend API Specification

All routes are versioned under `/api/v1/`. All endpoints return JSON; all money fields as integer paise converted to ₹ decimals at serialization; validation via Pydantic schemas in `backend/app/schemas/`. Enable CORS for `http://localhost:3000` only.

| Method & Path | Purpose |
|---|---|
| `POST /api/v1/documents/upload` | Multipart upload, one or many files; magic-byte validation; creates `Document` rows (`pending`), kicks off background processing. |
| `GET /api/v1/documents` | List documents + status. |
| `GET /api/v1/documents/{id}` | Document detail + its extracted transactions. |
| `DELETE /api/v1/documents/{id}` | Delete document, its file on disk, and its transactions. |
| `POST /api/v1/documents/{id}/retry` | Reset a `failed` or stalled `processing` document back to `pending` and re-trigger background processing. |
| `GET /api/v1/transactions` | List with filters (date range, category slug, document_id, free-text search, currency), sort, pagination. |
| `PATCH /api/v1/transactions/{id}` | Manual correction of date/description/merchant_detail/amount/category/mood_tag. |
| `GET /api/v1/dashboard/summary` | Aggregated totals (income, expenses, net) + by-category breakdown for a date range (INR-only; excludes non-INR rows without `amount_inr`). |
| `GET /api/v1/dashboard/trends` | Time-series data (monthly) for the trend chart. |
| `GET /api/v1/recurring` | List detected recurring groups. |
| `PATCH /api/v1/recurring/{id}` | Update status (`active/cancel_candidate/cancelled/ignored`) or label. |
| `GET /api/v1/recurring/{id}/price-history` | Amount-over-time series + drift flag for one group (8.1). |
| `GET /api/v1/recurring/overlaps` | Clustered redundant active subscriptions (8.13). |
| `GET /api/v1/recurring/renegotiation-candidates` | Long-unchanged bills worth renegotiating (8.14). |
| `GET /api/v1/insights/restaurants` | Per-restaurant order count, total spend, monthly spend, avg order value (6.6). |
| `GET /api/v1/insights/heatmap` | Daily totals for the calendar heatmap. |
| `GET /api/v1/insights/timing` | Spend bucketed by day-of-week/hour-of-day (8.3). |
| `GET /api/v1/insights/histogram` | Transaction amount distribution per category. |
| `GET /api/v1/insights/lifestyle-creep` | Trailing-month spend vs. income trend slopes; flags creep (8.1's sibling concept — see 8 intro). |
| `GET /api/v1/insights/cashflow-forecast` | 30-day projected daily balance (8.4). |
| `GET /api/v1/insights/seasonal-spikes` | Historical seasonal/festival spending spikes (8.6). |
| `GET /api/v1/insights/no-spend-streak` | Current/longest no-discretionary-spend streaks + calendar data (8.7). |
| `GET /api/v1/insights/roundup-savings?unit=` | Hypothetical round-up savings pot accumulation (8.8). |
| `GET /api/v1/insights/mood-spend` | Spend aggregated by mood tag (8.10). |
| `GET /api/v1/insights/cost-per-meal` | Avg food-delivery order cost vs. configured home-cooked estimate (8.12). |
| `GET /api/v1/budget?period=YYYY-MM` | Per-category budget rows (base, rollover_in, effective, live actual, pct_used, status) + derived overall totals; auto-initializes the period (computing rollover) on first access. |
| `POST /api/v1/budget/suggest` | Calls the AI to propose per-category amounts from history; returns suggestions, does not persist. |
| `POST /api/v1/budget` | Upsert `BudgetGoal` rows for a period (used by the setup wizard and for bulk edits). |
| `PATCH /api/v1/budget/{id}` | Edit a single category's `base_amount` or `warning_threshold_pct`. |
| `GET /api/v1/budget/explain/{category_slug}?period=YYYY-MM` | On-demand AI explanation of that category's status (6.4). |
| `GET /api/v1/goals` | List savings goals (general + seasonal funds). |
| `POST /api/v1/goals` | Create a savings goal. Validate `0 ≤ saved_so_far ≤ target_amount`. |
| `PATCH /api/v1/goals/{id}` | Edit a goal (amount, date, contribution, saved_so_far). Validate `0 ≤ saved_so_far ≤ target_amount`. |
| `DELETE /api/v1/goals/{id}` | Remove a goal. |
| `GET /api/v1/goals/collision-check` | Required vs. available monthly surplus across active goals with target_date; flags collisions (8.9). |
| `GET /api/v1/merchant-identities/suggestions` | Fuzzy-matched possible duplicate identities to review (8.11). |
| `POST /api/v1/merchant-identities/merge` | Confirm a merge of aliases into one canonical identity (8.11). |
| `GET /api/v1/settings` | Fetch the singleton `AppSettings` row. |
| `PATCH /api/v1/settings` | Update settings (balance override, safety buffer, home-meal cost, roundup unit, rollover_cap_multiplier, discretionary categories, mood threshold). |
| `POST /api/v1/savings-plan/generate` | (Re)generate the savings plan (budget-aware, optionally flag-aware) from current data. |
| `GET /api/v1/savings-plan/latest` | Fetch the most recent plan, including `budget_recap`. |
| `GET /api/v1/savings-plan/history` | List past plans. |
| `POST /api/v1/chat` | Send a chat message, get assistant reply, persists both. |
| `GET /api/v1/chat/history` | Fetch full chat history (response includes `Cache-Control: stale-while-revalidate=60`). |
| `GET /api/v1/export/transactions?format=csv` | Export all transactions (or filtered set) as CSV. |
| `GET /api/v1/export/all?format=json` | Full data export: transactions, budgets, goals, savings plans, chat history. |
| `POST /api/v1/admin/backup` | Trigger a manual SQLite backup — copies `spendlens.db` to `storage/backups/spendlens_{YYYYMMDD_HHMMSS}.db`. |
| `GET /api/v1/health` | Health check — returns server status, DB connectivity, and count of documents stuck in `processing` beyond 5 minutes. |

---

## 10. Frontend Specification

**Pages (Next.js App Router):**
- `/` — Dashboard/Overview: hero glass card with the **overall monthly budget** (big ₹ numeral, shimmering gradient progress bar, days-remaining caption) + a row of glowing per-category progress rings (see mockup `v2`), KPI cards (spent this month, income, net), spending trend chart, income/expense/net bar, savings-rate line, recent-transactions preview, "View Savings Plan" CTA.
- `/upload` — Drag-and-drop multi-file dropzone (react-dropzone), per-file status list (pending/processing/done/failed) with simple polling against `GET /api/v1/documents` every few seconds while anything is in progress. Documents stuck in `processing` beyond 5 minutes show a "Stalled — click to retry" button that calls `POST /api/v1/documents/{id}/retry`. If a scanned PDF page count exceeds `MAX_SCANNED_PDF_PAGES`, show a quota-warning dialog before confirming processing.
- `/transactions` — Full transaction table: search, category filter (using `slug`), date-range filter, sortable columns, inline category edit (dropdown → `PATCH`), pagination, an inline mood-tag badge/prompt (8.10) on rows that cross the configured threshold, and a "Foreign currency — excluded from totals" badge on non-INR rows without `amount_inr`.
- `/budget` — First-run: an AI-assisted setup wizard (call `/api/v1/budget/suggest`, show editable suggested amounts + rationale per category, "Save budget" → `/api/v1/budget`). Ongoing: per-category glass rows with effective budget, rollover badge when applicable (e.g. "+₹400 rolled over"), live actual spend, a colored progress ring/bar against that category's custom threshold, a per-row "Explain" button, inline threshold editing, rollover-history chart, and a recap teaser linking to `/savings-plan`.
- `/subscriptions` — Cards/list of `RecurringGroup` entries: merchant label, average amount, frequency, last-charged date, estimated annual cost, recurring-vs-one-off chart, subscription cost comparison chart, **price-drift badge per row (8.1), an overlap banner (8.13), and a renegotiation-nudge banner (8.14)**, action buttons to change status.
- `/insights` — The dense chart hub from Section 7: category-over-time stacked bar, top merchants, top restaurants by order count, monthly/total spend per restaurant (with the merchant_detail empty-state nudge), amount histograms, daily heatmap, day-of-week/hour-of-day timing chart, income→category→savings Sankey, month-over-month comparison, **lifestyle-creep trendline + banner, cash-flow forecast chart + tight/critical date flags, seasonal-spike chart with a "set up a sinking fund" CTA into `/goals`, no-spend streak calendar, round-up savings counter, mood-vs-spend chart, cost-per-meal panel, and the client-side what-if simulator.**
- `/goals` — New page. List of `SavingsGoal` cards (general goals and seasonal sinking funds together, visually distinguished), the goal-collision Gantt timeline (null-target-date goals shown as open-ended), and a form to create/edit goals (pre-fillable from a seasonal-spike suggestion).
- `/settings` — New page. Simple form over `AppSettings`: current balance override + as-of date, safety buffer amount, home-meal cost estimate, round-up unit selector, rollover cap multiplier, discretionary-category multi-select (used by the no-spend streak), mood-prompt threshold multiplier.
- `/savings-plan` — Latest plan: narrative summary, recommendation cards (action/rationale/estimated savings), suggested budget table, the full **budget recap table** (category/budgeted/actual/variance/note), "Regenerate Plan" button, dropdown to browse plan history.

**Persistent chat panel:** a slide-out panel (shadcn `Sheet`, restyled with `.glass`) mounted in the root layout, accessible from every page, backed by `/api/v1/chat` and `/api/v1/chat/history`. Chat history is fetched with `stale-while-revalidate` to avoid refetching on every page navigation.

**Styling:** apply the Section 2 visual system everywhere — glass cards, glow background mounted once in the root layout, ProgressRing/TactileButton/chart-card components, all money formatted via `Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })`, lucide-react icons.

---

## 11. Project Folder Structure

```
spendlens/
├── backend/
│   ├── alembic/                   # database migration scripts (init in Phase 1)
│   │   ├── env.py
│   │   ├── versions/              # one migration file per schema change
│   │   └── alembic.ini
│   ├── app/
│   │   ├── main.py                # includes startup recovery hook for stuck Documents
│   │   ├── config.py
│   │   ├── database.py            # WAL mode pragma set on every connection
│   │   ├── models/                # SQLAlchemy ORM models, incl. BudgetGoal, SavingsGoal, MerchantIdentity, AppSettings
│   │   ├── schemas/               # Pydantic request/response schemas + LLM response validation schemas
│   │   ├── routers/               # documents.py, transactions.py, dashboard.py, recurring.py, budget.py, insights.py, goals.py, merchant_identity.py, settings.py, savings_plan.py, chat.py, export.py, admin.py
│   │   ├── services/
│   │   │   ├── openrouter_client.py     # retry/backoff, primary+fallback model, LLM response schema validation
│   │   │   ├── document_parser.py
│   │   │   ├── pdf_parser.py            # includes scanned-PDF page count check
│   │   │   ├── image_parser.py          # 1000px max, HEIC→JPEG
│   │   │   ├── spreadsheet_parser.py
│   │   │   ├── categorizer.py
│   │   │   ├── recurring_detector.py
│   │   │   ├── budget_service.py        # uses AppSettings.rollover_cap_multiplier
│   │   │   ├── restaurant_analytics.py
│   │   │   ├── trend_insights.py        # lifestyle creep (8.1), seasonal spikes (8.6) using holidays library
│   │   │   ├── cashflow_forecast.py     # 8.4
│   │   │   ├── subscription_intel.py    # price drift (8.1), overlaps (8.13), renegotiation (8.14)
│   │   │   ├── habit_insights.py        # no-spend streak (8.7), roundup savings (8.8), mood-spend (8.10), cost-per-meal (8.12), timing (8.3)
│   │   │   ├── goals_service.py         # SavingsGoal CRUD + collision check (8.9), saved_so_far validation
│   │   │   ├── merchant_identity.py     # 8.11, IDENTITY_FUZZY_THRESHOLD=80
│   │   │   ├── settings_service.py      # AppSettings get/update
│   │   │   ├── savings_planner.py
│   │   │   ├── export_service.py        # CSV + JSON full export
│   │   │   └── chat_service.py          # max 10 turns history, ~2K token context cap
│   │   ├── prompts/               # prompt template constants from Section 3.3
│   │   └── utils/
│   │       ├── file_storage.py
│   │       ├── file_validation.py       # python-magic MIME type check
│   │       ├── json_repair.py
│   │       └── money.py                 # paise<->₹ helpers
│   ├── storage/
│   │   ├── uploads/
│   │   ├── backups/               # SQLite backup files (spendlens_YYYYMMDD_HHMMSS.db)
│   │   └── spendlens.db
│   ├── tests/
│   ├── requirements.txt
│   ├── .env.example
│   └── README.md
├── frontend/
│   ├── app/
│   │   ├── layout.tsx             # sidebar nav + GlowBackground + persistent chat panel
│   │   ├── globals.css            # .glass, .glow, .shimmer, .pulse-glow, fonts — ported from v2 mockup
│   │   ├── page.tsx               # dashboard
│   │   ├── upload/page.tsx
│   │   ├── transactions/page.tsx
│   │   ├── budget/page.tsx
│   │   ├── subscriptions/page.tsx
│   │   ├── insights/page.tsx
│   │   ├── goals/page.tsx
│   │   ├── settings/page.tsx
│   │   └── savings-plan/page.tsx
│   ├── components/
│   │   ├── ui/                    # shadcn components, restyled
│   │   ├── GlowBackground.tsx
│   │   ├── GlassCard.tsx
│   │   ├── ProgressRing.tsx
│   │   ├── TactileButton.tsx
│   │   ├── charts/                # BarChartCard, PieChartCard, HistogramCard, HeatmapCard, SankeyCard, GanttCard
│   │   ├── UploadDropzone.tsx
│   │   ├── TransactionsTable.tsx
│   │   ├── MoodTagPrompt.tsx
│   │   ├── BudgetSetupWizard.tsx
│   │   ├── BudgetCategoryRow.tsx
│   │   ├── RestaurantInsightsPanel.tsx
│   │   ├── CostPerMealPanel.tsx
│   │   ├── CashflowForecastChart.tsx
│   │   ├── SeasonalSpikeChart.tsx
│   │   ├── WhatIfSimulator.tsx
│   │   ├── NoSpendStreakCalendar.tsx
│   │   ├── RoundupSavingsCounter.tsx
│   │   ├── GoalCard.tsx
│   │   ├── GoalCollisionTimeline.tsx
│   │   ├── MerchantIdentityReview.tsx
│   │   ├── SettingsForm.tsx
│   │   ├── RecurringList.tsx
│   │   ├── SavingsPlanCard.tsx
│   │   ├── ChatPanel.tsx
│   │   └── Sidebar.tsx
│   ├── lib/                       # api.ts (all routes use /api/v1/ prefix), types.ts, currency.ts
│   ├── tests/                     # Vitest unit tests for component logic + Playwright E2E smoke tests
│   │   ├── unit/
│   │   └── e2e/                   # smoke tests: upload flow, budget wizard, plan generation
│   ├── package.json
│   ├── tailwind.config.ts
│   ├── .env.local.example
│   └── README.md
├── planning/                      # spec + mockups (not shipped)
└── README.md                      # root setup instructions
```

---

## 12. Environment Variables

**`backend/.env`**
```
OPENROUTER_API_KEY=
OPENROUTER_MODEL=google/gemma-4-31b-it:free
OPENROUTER_FALLBACK_MODEL=openai/gpt-oss-120b:free
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
DATABASE_URL=sqlite:///./storage/spendlens.db
UPLOAD_DIR=./storage/uploads
BACKUP_DIR=./storage/backups
MAX_UPLOAD_MB=15
MAX_SCANNED_PDF_PAGES=10
CORS_ORIGINS=http://localhost:3000
DEFAULT_CURRENCY=INR
DEFAULT_LOCALE=en-IN
```
User-tunable behavior defaults (rollover cap, drift thresholds, seasonal-spike threshold, mood multiplier, etc.) intentionally live in named code constants or the `AppSettings` table (Section 4/8), not env vars — they're product behavior, not deployment config.

**`frontend/.env.local`**
```
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_DEFAULT_CURRENCY=INR
NEXT_PUBLIC_DEFAULT_LOCALE=en-IN
```

---

## 13. Non-Functional Requirements

- **Database migrations:** all schema changes go through Alembic (`alembic revision --autogenerate`, then review and apply with `alembic upgrade head`). Never use `Base.metadata.create_all()` beyond the initial project bootstrap — after Phase 1, every schema change is a migration script.
- **SQLite WAL mode:** set `PRAGMA journal_mode=WAL` on every SQLAlchemy connection event in `database.py`. This allows concurrent reads during background-task writes, preventing `OperationalError: database is locked` during document processing.
- **Startup recovery:** on `app.startup`, reset `Document` rows stuck in `processing` to `pending`. Log a warning for each. The UI surfaces these as retryable.
- **Error handling:** every OpenRouter call wrapped in retry/backoff (Section 3.2); document/plan/budget-suggestion failures surface a clear `error_message`, never a silent failure or crash.
- **LLM response validation:** after `json_repair.py`, every LLM response is validated against a Pydantic schema specific to the call type (`ExtractionResultSchema`, `CategorizationResultSchema`, `SavingsPlanSchema`, etc.). Raise `LLMResponseValidationError` with the raw response on failure — never silently accept a partially valid response.
- **JSON robustness:** all LLM JSON outputs pass through the shared repair/parse helper before schema validation.
- **File validation:** every upload is validated with `python-magic` (MIME type must match extension) before being handed to parsers. Reject with HTTP 400 on mismatch.
- **Original files kept:** uploaded originals are stored on disk under `storage/uploads/` and linked from `Document.stored_path`; deleting a `Document` removes its file too.
- **Currency correctness:** all money stored as integer paise internally (Section 4) to avoid float rounding errors; converted to ₹ only at the API/display boundary; all frontend rendering goes through the shared `en-IN`/`INR` formatter — no ad-hoc formatting anywhere. Non-INR transactions without `amount_inr` are excluded from all aggregations and flagged in the UI.
- **API versioning:** all routes under `/api/v1/`. Never change a response shape without creating a new version.
- **Structured logging:** use Python's `logging` module with a JSON-structured format in production mode. Log at INFO level: every LLM call (model, token estimate, latency, retry count), every document processing stage transition, every background task start/end. Log at WARNING: startup recovery events, rate-limit hits, LLM validation failures. Never use `print()` for diagnostics.
- **Tunable constants are named, not magic numbers:** budget rollover cap (via `AppSettings.rollover_cap_multiplier`), price-drift threshold (`PRICE_DRIFT_THRESHOLD`), seasonal-spike threshold (`SEASONAL_SPIKE_THRESHOLD`), renegotiation thresholds (`RENEGOTIATION_AMOUNT_STABILITY`, `RENEGOTIATION_MIN_MONTHS`), mood-prompt multiplier, home-meal cost, safety buffer, round-up unit, fuzzy-match thresholds (`RECURRING_FUZZY_THRESHOLD`, `RESTAURANT_FUZZY_THRESHOLD`, `IDENTITY_FUZZY_THRESHOLD`) — all named constants.
- **Data export & backup:** `GET /api/v1/export/transactions` (CSV) and `GET /api/v1/export/all` (JSON) provide user-accessible data export. `POST /api/v1/admin/backup` copies `spendlens.db` to `storage/backups/` with a timestamp. On every `app.startup`, auto-create a backup if no backup exists from the current calendar day.
- **Frontend testing:** Vitest + React Testing Library for component unit tests (budget wizard state machine, goal collision math, what-if simulator calculations, currency formatter). Playwright for E2E smoke tests covering the three critical flows: file upload → transaction visible, budget setup wizard, savings plan generation.
- **Honesty about data limits:** the app has no live bank-balance feed and no real money movement (round-up savings, sinking funds, goal "saved_so_far") — the UI must never imply these are real account balances or automated transfers; label them clearly as planning/illustrative tools. The what-if simulator must display both required disclaimers (Section 8.5).
- **Architectural boundary:** this is a single-user app with no `user_id` in any table. If multi-user support is ever added, every model needs a `user_id` column, every query needs a user scope, and a migration is required for all tables. Document this in the README as a known boundary.
- **No auth:** no login/signup, no per-user data isolation — intentionally a single-user local tool for v1.
- **Tests (backend):** pytest unit tests for all deterministic logic — CSV/Excel column auto-detection, recurring-detection heuristics, JSON-repair helper, amount sign normalization, budget rollover math and threshold-status calculation, restaurant entity-resolution grouping, lifestyle-creep slope calculation, price-drift percentage calculation, cash-flow forecast projection logic, seasonal-spike detection, no-spend-streak calculation, round-up accumulation math, goal-collision math, merchant-identity fuzzy-grouping, saved_so_far bounds validation, foreign currency exclusion from aggregations. Mock the OpenRouter client in tests.

---

## 14. Build Order (do this in phases, get each working before moving on)

1. **Scaffold:** repo structure above, FastAPI app with health-check route (`GET /api/v1/health`), Next.js app with Tailwind/shadcn/Vitest/Playwright installed, `globals.css` ported from the `v2` mockup (glass/glow/shimmer/pulse classes), both running locally and able to reach each other (CORS configured). **In this phase:** initialize Alembic (`alembic init alembic`), set WAL mode pragma in `database.py`, add `/api/v1/` prefix to all routers, configure structured logging, install `python-magic` and `holidays` in `requirements.txt`, document system deps (`libheif`) in `README.md`.
2. **Data layer:** SQLAlchemy models (including `BudgetGoal`, `SavingsGoal`, `MerchantIdentity`, `AppSettings`, and all `Transaction` columns including `amount_inr`) + SQLite. **Generate and apply the initial Alembic migration.** Seed `Category` table — each row must include `slug` and `short_label` alongside the full `name`. Basic CRUD routers for `Document` and `Transaction`.
3. **Ingestion pipeline:** upload endpoint with `python-magic` file validation + `pdf_parser.py` (with scanned-PDF page-count check and user confirmation flow) / `image_parser.py` (1000px max) / `spreadsheet_parser.py` + `openrouter_client.py` (with primary+fallback model and response schema validation) + `EXTRACTION_PROMPT` wired end-to-end for one file type at a time (start with CSV — no LLM needed — then PDF, then images). Add startup recovery to `main.py`.
4. **Categorization + dashboard:** batched categorization call with `CategorizationResultSchema` validation, `dashboard/summary` and `dashboard/trends` endpoints (with non-INR exclusion), frontend Overview page with charts 1–4, built with the real `GlassCard`/`GlowBackground` components.
5. **Transactions page:** table with filters/search/pagination/inline edit. Foreign currency badge on excluded rows.
6. **Budget tracker:** `budget_service.py` (suggestion call, rollover math using `rollover_cap_multiplier`, threshold status), budget endpoints using `category_slug` in URLs, `/budget` setup wizard + ongoing tracker page with `ProgressRing` and rollover-history chart; wire the overall-budget hero card on `/`.
7. **Recurring detection:** heuristic grouping with named threshold constants + `/subscriptions` page with charts 16–17.
8. **Restaurant & core insights:** `restaurant_analytics.py` with named `RESTAURANT_FUZZY_THRESHOLD`, `/api/v1/insights/{restaurants,heatmap,timing,histogram}`, `/insights` page with charts 7–15, 18.
9. **Savings plan:** `savings_planner.py` (pulling budget targets + emitting `budget_recap`, validating against `SavingsPlanSchema`) + `/savings-plan` page including the budget recap table.
10. **Subscription intelligence:** `subscription_intel.py` (price drift with `PRICE_DRIFT_THRESHOLD`, overlaps, renegotiation with named constants) — extend `/subscriptions` with charts #20/#29 and the two banners.
11. **Behavioral insights:** `habit_insights.py` (timing/no-spend streak/round-up/mood/cost-per-meal) + `trend_insights.py` (lifestyle creep, seasonal spikes using `holidays` library) — extend `/insights` and add the mood-tag prompt to `/transactions`.
12. **Cash-flow & goals:** `cashflow_forecast.py`, `goals_service.py` (with `saved_so_far` validation and null-`target_date` handling), new `/goals` page with the collision Gantt timeline (null-target-date guard).
13. **Identity & settings:** `merchant_identity.py` with `IDENTITY_FUZZY_THRESHOLD=80`, new `/settings` page wired to `AppSettings` (including rollover_cap_multiplier field), confirm settings changes propagate live.
14. **Chat:** `chat_service.py` (max 10 turns history, ~2K token context cap, including budget, restaurant, and Section 8 flags) + persistent chat panel with stale-while-revalidate history.
15. **Polish & quality:** upload progress polling, stalled-document retry UI, scanned-PDF quota warning dialog, empty states (incl. the merchant_detail and timing-data nudges), loading/error states throughout, tactile hover/press interactions on every interactive element, both what-if simulator disclaimers, foreign currency badge in transactions table. **Export endpoints** (`export_service.py`, `GET /api/v1/export/transactions`, `GET /api/v1/export/all`). **Backup** (`POST /api/v1/admin/backup` + startup auto-backup). **Full pytest suite** for all deterministic backend logic. **Vitest unit tests** for budget wizard, currency formatter, goal collision math, what-if simulator. **Playwright smoke tests** for upload flow, budget wizard, plan generation.

---

## 15. Setup & Run (local dev only)

```bash
# System dependencies (required before pip install)
# macOS:
brew install libheif libmagic

# Ubuntu/Debian:
# sudo apt install libheif-dev libmagic-dev

# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env           # add OPENROUTER_API_KEY and OPENROUTER_FALLBACK_MODEL
alembic upgrade head           # apply all migrations (run this after every new migration)
uvicorn app.main:app --reload --port 8000

# Frontend (separate terminal)
cd frontend
npm install
cp .env.local.example .env.local
npm run dev   # http://localhost:3000

# Run backend tests
cd backend && pytest
pytest tests/test_budget_service.py   # single file
pytest -k "test_rollover"             # single test by name

# Run frontend tests
cd frontend
npm run test          # Vitest unit tests
npm run test:e2e      # Playwright E2E smoke tests
```

---

## 16. Definition of Done

- Upload a PDF bank statement, a photographed receipt, a Swiggy/Zomato order screenshot, and a CSV export — all four produce correctly extracted, categorized transactions visible in `/transactions`, with amounts in ₹ and Indian digit grouping.
- The frontend visually matches `SpendLens_Design_Mockup_v2.html`: dark glow background, glass cards with specular highlight, shimmering budget bar, pulsing over-budget ring, tactile hover/press states on buttons and cards.
- `/budget` lets you run the AI suggestion wizard, save a budget, see live per-category status against custom thresholds, see a rollover badge after a month where you underspent, and get an on-demand "explain" for any category.
- `/insights` shows the restaurant bar chart (order count), monthly spend per restaurant, and total spend per restaurant, correctly populated from `merchant_detail` when Swiggy/Zomato screenshots are uploaded, with a clear nudge when only bank-statement-level data is available.
- `/subscriptions` shows detected recurring items with correct frequency, a price-drift badge on a subscription with rising cost, an overlap banner when two clustered subscriptions are both active, and a renegotiation nudge on a long-unchanged bill.
- `/insights` additionally shows a lifestyle-creep banner once enough history exists, a 30-day cash-flow forecast that correctly flags a tight/critical date when a starting balance is available, a seasonal-spike chart with a working "set up a sinking fund" link, a no-spend streak count, a round-up savings total, a mood-vs-spend chart once transactions are tagged, and a cost-per-meal panel.
- `/goals` lets you create a general goal and a seasonal fund, correctly flags a collision when two goals' required contributions exceed available monthly surplus, and renders open-ended bars for goals with no target date.
- `/settings` changes (e.g. home-meal cost, safety buffer, rollover cap multiplier) visibly propagate to the relevant insight panels without a server restart.
- A fuzzy-duplicate merchant/identity pair produces a merge suggestion, and confirming the merge updates trend charts and chat answers to use the canonical name.
- `/savings-plan` produces a concrete, data-grounded plan with realistic ₹ recommendations and a budget recap table that matches the numbers shown on `/budget`.
- The chat panel answers a question like "how much did I spend on Swiggy last month?" correctly from real uploaded data, citing ₹ amounts, and can reference current budget status or an active Section 8 flag when relevant. Chat context never exceeds 10 turns of history or ~2K tokens of data summary.
- A scanned PDF with more than `MAX_SCANNED_PDF_PAGES` pages shows a quota-warning dialog before processing begins.
- Non-INR transactions are visible in `/transactions` with a "Foreign currency — excluded from totals" badge and do not appear in dashboard aggregations.
- `GET /api/v1/export/transactions?format=csv` downloads a valid CSV of all transactions.
- `POST /api/v1/admin/backup` creates a timestamped backup of `spendlens.db` in `storage/backups/`.
- A stalled `processing` document shows a "Stalled — click to retry" button and reprocesses correctly on click.
- No OpenRouter call is made per-transaction, for arithmetic threshold checks, or for any chart/aggregation in Section 7 or any feature in Section 8 — all of those are deterministic. Categorization and extraction are batched as specified, and budget "explain" / recap calls only fire on explicit user action.
- Hitting OpenRouter's free-tier rate limit produces a clear, handled error in the UI — not a crash. The fallback model is automatically attempted before surfacing the error.
- `alembic upgrade head` applies all migrations cleanly on a fresh database. `pytest` passes all backend unit tests. Playwright smoke tests pass for upload, budget wizard, and plan generation flows.
