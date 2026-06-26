# SpendLens

A personal finance analyzer built for Indian users (INR / ₹). Upload bank statements in any format — PDF, CSV, Excel, or image — and get AI-powered spending insights, category budgets, recurring-transaction detection, restaurant analytics, and a full chat assistant, all running locally with zero cloud dependency beyond a single LLM API key.

---

## Screenshots

### Overview Dashboard
![Overview](docs/screenshots/overview.png)

### Transactions
![Transactions](docs/screenshots/transactions.png)

### Insights
![Insights](docs/screenshots/insights.png)

### Budget Tracker
![Budget](docs/screenshots/budget.png)

### Upload
![Upload](docs/screenshots/upload.png)

### Subscriptions
![Subscriptions](docs/screenshots/subscriptions.png)

---

## Features

| Feature | Details |
|---|---|
| **Multi-format upload** | PDF (text + scanned), CSV, Excel, HEIC/JPEG images |
| **AI categorization** | Batches up to 100 transactions per LLM call |
| **UPI name extraction** | Token-based parser strips bank codes, numeric refs, honorifics — returns clean names like "Zomato", "Swiggy", "Jaya Pinneboy" |
| **Budget tracker** | AI-suggested limits per category, rollover logic, over/warning/ok status rings |
| **Recurring detection** | Heuristic grouping + fuzzy matching; ambiguous clusters labelled by LLM |
| **Subscription intelligence** | Price-drift detection, overlap clustering, renegotiation nudges |
| **Restaurant analytics** | Per-platform spend ranking, monthly stacked bar, cost-per-meal vs home-cook comparison |
| **Behavioral insights** | No-spend streaks, round-up savings, timing heatmap, lifestyle-creep slope |
| **Savings goals** | CRUD + Gantt collision timeline |
| **Savings plan** | AI-generated narrative plan with budget recap table |
| **Chat assistant** | Context-filtered conversation over your own data |
| **People analytics** | Groups expense transactions by parsed payee name; recurring vs one-off; all-time view |
| **Cash flow forecast** | 30-day daily-balance projection |

---

## Tech Stack

### Frontend
- **Next.js 15** — App Router, TypeScript, server components for SSR data fetch
- **Tailwind CSS** + custom `globals.css` — "tactile cinematic glass" design system (`.glass`, `.glow`, `.shimmer`)
- **Recharts** — all charts (area, bar, line, pie/donut, heatmap, Gantt)
- **lucide-react** — icons
- **react-dropzone** — drag-and-drop upload

### Backend
- **FastAPI** (Python 3.11+) — all routes under `/api/v1/`
- **SQLAlchemy 2** ORM + **Alembic** migrations
- **SQLite** with WAL mode (single-user, local-first)
- **Pydantic v2** — request/response validation
- **OpenRouter API** — LLM gateway; default model `google/gemma-4-31b-it:free`, automatic fallback to `OPENROUTER_FALLBACK_MODEL` on 503

### Document Parsing
| Format | Library |
|---|---|
| PDF (text) | `pdfplumber` |
| PDF (scanned) | `pymupdf` |
| CSV / Excel | `pandas` + `openpyxl` |
| Images (JPEG, PNG, HEIC) | `Pillow` + `pillow-heif` |
| MIME validation | `python-magic` |

### Analytics
- **`rapidfuzz`** — fuzzy matching (recurring detection 85, restaurant grouping 90, UPI identity merging 80)
- **`holidays`** — Indian lunar-calendar dates for seasonal-spike detection
- All Section 8 behavioral analytics are 100% deterministic — zero LLM calls

---

## Project Structure

```
budget_tracker/
├── backend/
│   ├── app/
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── schemas/         # Pydantic request/response schemas
│   │   ├── routers/         # One file per domain
│   │   │   ├── dashboard.py
│   │   │   ├── transactions.py
│   │   │   ├── budget.py
│   │   │   ├── recurring.py
│   │   │   ├── insights.py
│   │   │   ├── goals.py
│   │   │   ├── chat.py
│   │   │   └── ...
│   │   ├── services/        # All business logic
│   │   │   ├── openrouter_client.py
│   │   │   ├── document_parser.py
│   │   │   ├── categorizer.py
│   │   │   ├── recurring_detector.py
│   │   │   ├── budget_service.py
│   │   │   ├── restaurant_analytics.py
│   │   │   ├── trend_insights.py
│   │   │   ├── cashflow_forecast.py
│   │   │   ├── subscription_intel.py
│   │   │   ├── habit_insights.py
│   │   │   ├── savings_planner.py
│   │   │   └── chat_service.py
│   │   ├── prompts/         # 6 LLM prompt template constants
│   │   ├── utils/
│   │   │   ├── upi_parser.py    # Token-based UPI description parser
│   │   │   ├── json_repair.py   # Strips markdown fences, recovers partial JSON
│   │   │   ├── money.py         # Paise ↔ ₹ helpers
│   │   │   └── file_storage.py
│   │   ├── database.py      # SQLite WAL mode setup
│   │   └── main.py
│   ├── alembic/             # Database migrations
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── app/
│   │   ├── layout.tsx       # Sidebar nav + persistent ChatPanel
│   │   ├── globals.css      # Glass/glow/motion design tokens
│   │   ├── page.tsx         # Dashboard (Overview)
│   │   ├── transactions/
│   │   ├── budget/
│   │   ├── subscriptions/
│   │   ├── insights/
│   │   ├── goals/
│   │   ├── savings-plan/
│   │   ├── upload/
│   │   └── settings/
│   ├── components/
│   │   ├── KpiCard.tsx
│   │   ├── GlassCard.tsx
│   │   ├── ProgressRing.tsx
│   │   ├── DashboardClient.tsx
│   │   └── charts/
│   │       ├── PieChartCard.tsx
│   │       ├── AreaChartCard.tsx
│   │       ├── BarChartCard.tsx
│   │       └── LineChartCard.tsx
│   ├── lib/
│   │   ├── api.ts           # Typed fetch wrappers for every endpoint
│   │   ├── types.ts         # Shared TypeScript interfaces
│   │   └── currency.ts      # Intl.NumberFormat en-IN / ₹ helper
│   └── .env.local.example
│
├── planning/                # Spec + design mockup
└── docs/
    └── screenshots/
```

---

## Quick Start

### System dependencies (macOS)

```bash
brew install libheif libmagic
```

### 1 — Backend

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Add OPENROUTER_API_KEY to .env

alembic upgrade head          # create / migrate the database
uvicorn app.main:app --reload --port 8000
```

### 2 — Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev                   # http://localhost:3000
```

The backend runs on **port 8000**, the frontend on **port 3000**. CORS is configured for `localhost:3000` only.

---

## Environment Variables

### `backend/.env`

| Variable | Default | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | — | **Required.** Your OpenRouter key |
| `OPENROUTER_MODEL` | `google/gemma-4-31b-it:free` | Primary LLM model |
| `OPENROUTER_FALLBACK_MODEL` | `openai/gpt-oss-120b:free` | Auto-tried on 503 / model_unavailable |
| `DATABASE_URL` | `sqlite:///./storage/spendlens.db` | SQLite path |
| `UPLOAD_DIR` | `./storage/uploads` | Where uploaded files are stored |
| `MAX_SCANNED_PDF_PAGES` | `10` | Pages above this trigger a quota warning |
| `CORS_ORIGINS` | `http://localhost:3000` | Allowed CORS origins |

### `frontend/.env.local`

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` |

---

## Data Model Key Decisions

- **All money stored as integer paise** — never floats. Convert to ₹ only at the display boundary via `currency.ts`.
- `Transaction.amount` — negative = expense (money out), positive = income / refund.
- `BudgetGoal.effective_amount = base_amount + rollover_in` — rollover capped at `base_amount × AppSettings.rollover_cap_multiplier` (default 1.0).
- `AppSettings` is a **singleton row** (`id = 1`) — all user-tunable defaults live here.
- `Category` has three name fields: `name` (full, used in LLM prompts), `slug` (URL-safe, API params), `short_label` (chart labels).
- **No `user_id` anywhere** — single-user local app by design. Multi-user would require migrating every table.

---

## LLM Rate-Limit Architecture

OpenRouter free tier is **50 requests/day**. Every design decision respects this hard limit:

- Only **6 prompt templates** exist — extraction, categorization, budget suggestion, budget explain, recurring label, savings plan, chat system.
- **Batch categorization** — up to ~100 transactions per call, never one-per-transaction.
- **Scanned PDFs** — pages above `MAX_SCANNED_PDF_PAGES` trigger a quota-warning dialog before processing.
- **CSV/Excel parsing is LLM-free** by default — falls back only if header auto-detection fails.
- **All behavioral analytics (Section 8) are 100% deterministic** — no LLM calls.
- **All LLM results are cached in the DB** — never re-called for already-processed data.
- `json_repair.py` strips markdown fences and recovers partial JSON before Pydantic validation.
- Automatic fallback to `OPENROUTER_FALLBACK_MODEL` on 503 before surfacing an error.

---

## Running Tests

```bash
# Backend
cd backend
pytest                                     # all tests
pytest tests/test_budget_service.py        # single file
pytest -k "test_rollover"                  # single test by name

# Frontend
cd frontend
npm run test         # Vitest unit tests
npm run test:e2e     # Playwright E2E smoke tests
```

---

## Design System

The UI uses a "tactile cinematic glass" aesthetic defined in `frontend/app/globals.css`:

- **Never flat backgrounds** — always the radial-gradient canvas + fixed glow blobs
- `.glass` — `backdrop-filter: blur(34px)` + layered box-shadows + `::before` specular highlight
- **7-color palette only**: purple `#b79bff`, teal `#26e6c0`, coral `#ff9a63`, amber `#ffc862`, red `#ff5c6e`, blue `#62b2ff`, green `#3ee08a`
- **Fonts**: Space Grotesk for numerals/headings, Inter for body
- **All money** formatted via `lib/currency.ts` — Indian locale, ₹ symbol, paise shown where non-zero

---

## API Reference (summary)

All routes are prefixed `/api/v1/`.

| Method | Path | Description |
|---|---|---|
| `POST` | `/documents/upload` | Upload and parse a bank statement |
| `GET` | `/transactions` | List transactions with filters |
| `PATCH` | `/transactions/{id}` | Edit category / description / mood tag |
| `GET` | `/dashboard/summary` | KPIs: income, expenses, net, savings rate, by-category |
| `GET` | `/dashboard/trends` | Monthly totals for area/bar/line charts |
| `GET` | `/dashboard/people` | Payee-level spend grouped by parsed UPI name |
| `GET` | `/budget/goals` | List budget goals for a period |
| `POST` | `/budget/suggest` | AI-suggest budgets from past N months |
| `POST` | `/budget/rollover` | Copy goals from one period to another |
| `GET` | `/recurring` | Recurring transaction groups |
| `GET` | `/insights/restaurant` | Restaurant & food delivery analytics |
| `GET` | `/insights/trends` | Lifestyle-creep slope, seasonal spikes |
| `GET` | `/insights/habits` | No-spend streaks, round-up, timing heatmap |
| `GET` | `/insights/subscriptions` | Price-drift, overlap clusters, renegotiation nudges |
| `GET` | `/goals` | Savings goals |
| `POST` | `/savings-plan/generate` | AI-generated narrative savings plan |
| `POST` | `/chat` | Chat message with financial context |
| `GET` | `/settings` | App settings (singleton) |
| `PUT` | `/settings` | Update app settings |
