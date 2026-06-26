# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**SpendLens** — a personal finance analyzer web app for an Indian user (currency: INR/₹). The full specification lives in `planning/SpendLens_Claude_Code_Prompt.md`. The locked-in visual reference is `planning/SpendLens_Design_Mockup_v2.html` — open it in a browser before implementing any frontend work. The project is currently in the scaffolding phase.

## Tech Stack

- **Frontend:** Next.js 14+ (App Router, TypeScript), Tailwind CSS + `globals.css` for glass/glow/motion system, shadcn/ui (restyled), Recharts, lucide-react, react-dropzone. Lives at `frontend/`.
- **Backend:** FastAPI (Python 3.11+), SQLAlchemy ORM, **Alembic** (migrations), Pydantic v2, SQLite (WAL mode on every connection), uvicorn. Lives at `backend/`.
- **AI:** OpenRouter API (`https://openrouter.ai/api/v1`) — default model `google/gemma-4-31b-it:free`. `OPENROUTER_MODEL` (primary) and `OPENROUTER_FALLBACK_MODEL` (default `openai/gpt-oss-120b:free`) env vars; fallback is tried automatically on 503/`model_unavailable`.
- **Document parsing:** `pdfplumber`/`pymupdf` (PDFs), `pandas`/`openpyxl` (CSV/Excel), `Pillow`/`pillow-heif` (images). `pillow-heif` needs `brew install libheif` (macOS) or `sudo apt install libheif-dev`.
- **File validation:** `python-magic` — MIME-type check on upload (needs `brew install libmagic` / `sudo apt install libmagic-dev`).
- **Festival calendar:** `holidays` (PyPI) — Indian lunar-calendar holiday dates for seasonal-spike detection (Section 8.6).
- **Fuzzy matching:** `rapidfuzz` — different thresholds per feature: recurring detection `RECURRING_FUZZY_THRESHOLD=85`, restaurant grouping `RESTAURANT_FUZZY_THRESHOLD=90`, UPI identity merging `IDENTITY_FUZZY_THRESHOLD=80`.

## Dev Commands

```bash
# System deps (macOS)
brew install libheif libmagic

# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env           # add OPENROUTER_API_KEY and OPENROUTER_FALLBACK_MODEL
alembic upgrade head           # apply all migrations
uvicorn app.main:app --reload --port 8000

# Frontend (separate terminal)
cd frontend
npm install
cp .env.local.example .env.local
npm run dev   # http://localhost:3000

# Tests
cd backend && pytest
pytest tests/test_budget_service.py   # single test file
pytest -k "test_rollover"             # single test by name

cd frontend
npm run test        # Vitest unit tests
npm run test:e2e    # Playwright E2E smoke tests
```

## Architecture

### Backend (`backend/app/`)

```
models/         — SQLAlchemy ORM (Document, Transaction, Category, RecurringGroup,
                  BudgetGoal, SavingsPlan, SavingsGoal, ChatMessage, MerchantIdentity, AppSettings)
schemas/        — Pydantic request/response schemas
routers/        — one file per domain (documents, transactions, dashboard, recurring,
                  budget, insights, goals, merchant_identity, settings, savings_plan, chat)
services/       — all business logic (see below)
prompts/        — the 6 LLM prompt template constants (EXTRACTION, CATEGORIZATION,
                  BUDGET_SUGGESTION, BUDGET_EXPLAIN, RECURRING_LABEL, SAVINGS_PLAN, CHAT_SYSTEM)
utils/          — file_storage.py, json_repair.py, money.py (paise↔₹ helpers)
storage/        — uploads/ dir + spendlens.db
```

Key services:
- `openrouter_client.py` — single shared LLM client with retry/backoff (max 3 attempts, respects `Retry-After`)
- `document_parser.py` — dispatcher; delegates to `pdf_parser.py`, `image_parser.py`, or `spreadsheet_parser.py`
- `categorizer.py` — batched categorization (up to ~100 transactions per call)
- `recurring_detector.py` — heuristic grouping + ambiguous cluster labeling via LLM
- `budget_service.py` — AI-assisted suggestion, rollover math, threshold status
- `restaurant_analytics.py` — SQL aggregation for restaurant/food-delivery insights
- `trend_insights.py` — lifestyle-creep slope, seasonal spikes
- `cashflow_forecast.py` — 30-day daily-balance projection
- `subscription_intel.py` — price-drift, overlap clustering, renegotiation nudges
- `habit_insights.py` — no-spend streak, round-up savings, mood-spend, cost-per-meal, timing heatmap
- `goals_service.py` — SavingsGoal CRUD + collision check
- `merchant_identity.py` — fuzzy-match UPI identity merging
- `savings_planner.py` — builds spending summary, calls SAVINGS_PLAN_PROMPT, stores SavingsPlan
- `chat_service.py` — context-filtered conversation with data

### Frontend (`frontend/`)

```
app/
  layout.tsx          — sidebar nav + GlowBackground + persistent ChatPanel (root)
  globals.css         — .glass, .glow, .shimmer, .pulse-glow CSS classes (ported from v2 mockup)
  page.tsx            — Dashboard/Overview
  upload/             — drag-drop file upload with polling
  transactions/       — full table with filters, inline edit, mood-tag prompts
  budget/             — AI setup wizard + per-category tracker with progress rings
  subscriptions/      — recurring groups with price-drift/overlap/renegotiation banners
  insights/           — dense chart hub (charts #7–#29)
  goals/              — SavingsGoal cards + Gantt collision timeline
  settings/           — AppSettings form
  savings-plan/       — narrative plan + budget recap table

components/
  GlassCard, GlowBackground, ProgressRing, TactileButton, StatusPill — base design system
  charts/             — BarChartCard, PieChartCard, HistogramCard, HeatmapCard, SankeyCard, GanttCard
  (+ feature-specific components per spec Section 11)

lib/
  api.ts              — typed fetch wrappers
  types.ts            — shared TypeScript types
  currency.ts         — Intl.NumberFormat('en-IN', {style:'currency', currency:'INR'}) helper
```

### Data Model Key Decisions

- **All money stored as integer paise** (never float) — convert to ₹ only at the API/display boundary.
- `Transaction.amount`: negative = expense (money out), positive = income/refund.
- `Transaction.amount_inr`: nullable — non-INR transactions are excluded from all aggregations if this is null.
- `BudgetGoal.effective_amount = base_amount + rollover_in` (rollover capped at `base_amount × AppSettings.rollover_cap_multiplier`, default 1.0; never goes negative).
- `AppSettings` is a **singleton row** (`id=1`) holding all user-tunable defaults, including `rollover_cap_multiplier`.
- `Category` has three name fields: `name` (full, used in LLM prompts), `slug` (URL-safe, used in API params), `short_label` (chart labels/pills).
- `SavingsGoal.saved_so_far` is validated at API layer: `0 ≤ saved_so_far ≤ target_amount`.
- **No `user_id` anywhere** — known architectural boundary; multi-user would require migrating every table.

## LLM Rate-Limit Architecture

OpenRouter free tier: **50 requests/day**. This is a hard constraint that shapes everything:

- **Only 6 prompt templates exist** — see `backend/app/prompts/`. Nothing in Section 7 (charts) or Section 8 (behavioral analytics) uses an LLM.
- **Batch categorization** — up to ~100 transactions per call, never one-per-transaction.
- **Scanned PDFs** — if page count > `MAX_SCANNED_PDF_PAGES` (default 10), surface a quota-warning dialog before processing (1 LLM call per page).
- **CSV/Excel parsing is LLM-free** by default — only falls back if header auto-detection fails.
- **Section 8 features are 100% deterministic** — all arithmetic/SQL/rapidfuzz, zero LLM calls.
- **All LLM results are cached** in the database — never re-called for already-processed data.
- `json_repair.py` strips markdown fences and recovers partial JSON, then every response is validated against a Pydantic schema before use.
- **Fallback model** — `OPENROUTER_FALLBACK_MODEL` is tried automatically on 503/unavailable before surfacing an error.

## Visual Design System

Implement the "tactile cinematic glass" style from `SpendLens_Design_Mockup_v2.html`:
- **Never use flat backgrounds** — always the radial-gradient canvas + fixed glow blobs.
- **`.glass` class** uses `backdrop-filter: blur(34px)` + layered box-shadows + `::before` specular highlight.
- Use **Tailwind only for layout/spacing**; all glass/glow/animation goes in `globals.css` named classes.
- **All money formatted** via the shared `currency.ts` helper — never hand-rolled formatting.
- Color palette (use these 7 only): purple `#b79bff`, teal `#26e6c0`, coral `#ff9a63`, amber `#ffc862`, red, blue, green.
- Fonts: `Space Grotesk` for numerals/headings, `Inter` for body.

## Build Order

Follow the 15-phase order in `planning/SpendLens_Claude_Code_Prompt.md` Section 14. **Phase 1 must include:** Alembic init, WAL mode in `database.py`, `/api/v1/` prefix on all routes, structured logging, `python-magic` + `holidays` in requirements. **Phase 2** generates the initial Alembic migration. Never skip `alembic upgrade head` after any model change.

## Environment Variables

- `backend/.env`: `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `OPENROUTER_FALLBACK_MODEL`, `DATABASE_URL`, `UPLOAD_DIR`, `BACKUP_DIR`, `MAX_SCANNED_PDF_PAGES=10`, `CORS_ORIGINS=http://localhost:3000`
- `frontend/.env.local`: `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`

All routes are under `/api/v1/`. CORS is enabled for `localhost:3000` only — no auth, no multi-user, single-user local app by design.

