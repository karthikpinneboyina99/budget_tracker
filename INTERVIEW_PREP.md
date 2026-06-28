# SpendLens — Interview Preparation Guide

> Complete documentation for the SpendLens personal finance analyzer web app.
> Use this guide to explain every design decision, technical choice, and feature confidently in an interview.

---

## TABLE OF CONTENTS

1. [Elevator Pitch](#1-elevator-pitch)
2. [Problem Statement](#2-problem-statement)
3. [Solution Overview](#3-solution-overview)
4. [Tech Stack — What, Why, and Trade-offs](#4-tech-stack)
5. [Architecture Deep Dive](#5-architecture-deep-dive)
6. [Database Design](#6-database-design)
7. [Backend — Services and Business Logic](#7-backend)
8. [LLM / AI Integration](#8-llm--ai-integration)
9. [Frontend — Pages and Components](#9-frontend)
10. [Key Features Explained](#10-key-features-explained)
11. [Security and Validation](#11-security-and-validation)
12. [Performance Decisions](#12-performance-decisions)
13. [Testing Strategy](#13-testing-strategy)
14. [Challenges and How You Solved Them](#14-challenges-and-how-you-solved-them)
15. [What You Would Do Differently](#15-what-you-would-do-differently)
16. [Common Interview Questions — With Answers](#16-common-interview-questions)
17. [Data Flow Walkthroughs](#17-data-flow-walkthroughs)
18. [API Reference Cheat Sheet](#18-api-reference-cheat-sheet)
19. [Numbers to Remember](#19-numbers-to-remember)

---

## 1. ELEVATOR PITCH

> "SpendLens is a personal finance analyzer for Indian users. You upload your bank statements (PDF, CSV, Excel, or even a photo of a receipt), and the app automatically extracts all your transactions, categorizes them, detects recurring subscriptions, and gives you insights like lifestyle creep, seasonal spending spikes, and restaurant spending trends — all without sharing your data with any third-party service. There's also an AI chat assistant you can ask questions like 'Why did I overspend in June?' and it answers based on your actual data."

**One sentence version:**
> "It's a self-hosted, privacy-first personal finance tool that turns your bank statement PDFs into actionable spending insights using AI — designed specifically for INR and Indian spending patterns."

---

## 2. PROBLEM STATEMENT

### The Real-World Problem

Most Indians receive their bank statements as:
- PDF files (downloaded from net banking)
- Monthly email attachments
- Physical paper slips
- UPI app CSV exports

The problems are:

| Problem | Impact |
|---------|--------|
| Bank PDFs are unstructured — every bank has a different format | No tool can automatically read them without custom code |
| Existing apps (Walnut, ET Money) require connecting your bank account | Privacy risk — you're sharing live bank credentials |
| Most finance apps are built for USD/Western spending patterns | Festival seasons, UPI payments, Indian merchant names are not understood |
| Subscription overload is invisible | Users don't realize they're paying for 5 streaming services simultaneously |
| People have no awareness of "lifestyle creep" | Spending slowly rises with income but nobody notices until savings drop |

### Why Existing Solutions Fall Short

- **Manual spreadsheets:** Tedious, error-prone, no pattern detection
- **Bank apps:** Show raw transactions with no intelligence
- **Mint / YNAB:** US-centric, require live bank connections, no INR support
- **Indian apps (Walnut, Fi):** Require SMS access or bank linking — privacy invasive

### The SpendLens Solution

- Upload your statement once, locally — **no bank connection required**
- AI extracts transactions from any PDF/CSV/image format
- All processing happens on your own machine — **data never leaves your device**
- Built-in understanding of Indian spending: UPI, festival seasons, INR formatting
- Persistent AI chat that actually knows your spending data

---

## 3. SOLUTION OVERVIEW

### What the App Does — Feature by Feature

**1. Document Upload & Parsing**
- Drag-and-drop bank statements (PDF, CSV, Excel, JPEG, PNG, HEIC)
- AI reads the document and extracts every transaction automatically
- Supports native PDFs (text-based) and scanned PDFs (image-based OCR)

**2. Automatic Categorization**
- 17 predefined categories: Groceries, Dining, Online Food Delivery, Transport, Subscriptions, Utilities, Housing, Entertainment, Shopping, Healthcare, Travel, Personal Care, Education, Income, Transfers, Fees, Other
- Keyword-based detection (instant, uses zero AI quota) — "Swiggy" → Food Delivery, "Ola" → Transport
- Users can override any category inline

**3. Budget Management**
- Set monthly spending limits per category
- AI suggests budgets based on your 3-month spending history
- Rollover: unspent budget from last month carries forward (capped to prevent bloat)
- Visual progress rings with color-coded status (green/amber/red)

**4. Subscription & Recurring Detection**
- Automatically identifies recurring payments (Netflix, Spotify, phone bill, gym)
- Detects price drift — if Netflix went from ₹199 to ₹299
- Identifies subscription overlaps (e.g., Netflix + Prime + Hotstar = redundant)
- One-click cancel tracking

**5. Analytics & Insights (29 charts total)**
- **Lifestyle creep detection:** Mathematical slope analysis — is your spending growing faster than income?
- **Seasonal spikes:** Detects Diwali, wedding season, year-end spending spikes
- **Restaurant analytics:** Top-10 restaurants ranked by spend, monthly trend per restaurant
- **Daily heatmap:** Calendar grid showing your busiest spending days
- **No-spend streak tracker:** Gamification — how many days without spending?
- **Mood tagging:** Tag transactions as happy/stressed/bored/necessary/regret, then see your emotional spending patterns
- **Cost-per-meal:** Compare Swiggy/Zomato delivery cost vs. estimated home cooking

**6. AI Savings Plan**
- One click generates a personalized savings recommendation
- Includes specific budget cuts per category with ₹ amounts
- Projects your total monthly savings if you follow the plan

**7. AI Chat Assistant**
- Ask any question: "What did I spend the most on this month?" or "Am I on track for my Emergency Fund goal?"
- Context-aware: the AI knows your actual budget status, spending patterns, and goals
- Conversation history is saved

**8. Savings Goals**
- Set goals: Emergency Fund ₹2L, Europe Vacation ₹80,000, etc.
- Tracks monthly progress
- Detects goal collisions — if two goals compete for the same monthly surplus, it warns you
- Gantt-style timeline visualization

---

## 4. TECH STACK

### Full Stack Overview

```
Frontend                    Backend                     AI / Storage
─────────────────────────   ─────────────────────────   ─────────────────────────
Next.js 15 (App Router)     FastAPI (Python 3.11+)      OpenRouter API
React 19                    SQLAlchemy 2.0 (ORM)          └─ google/gemma-4-31b:free
TypeScript                  Alembic (migrations)          └─ openai/gpt-oss-120b:free (fallback)
Tailwind CSS 4              SQLite (WAL mode)           pdfplumber (PDF text)
Recharts                    Pydantic v2                 pymupdf (scanned PDFs)
lucide-react                uvicorn (ASGI server)       pandas (CSV/Excel)
react-dropzone              python-magic (MIME check)   rapidfuzz (fuzzy matching)
                            holidays (Indian festivals) Pillow / pillow-heif (images)
```

### Why Each Technology Was Chosen

#### Next.js (Frontend)
- **Why:** App Router supports server-side rendering (SSR) for initial page loads — data is fetched on the server before sending HTML to browser, so pages feel instant
- **Alternative considered:** Plain React (Create React App) — rejected because no built-in SSR
- **Trade-off:** More complex mental model (Server Components vs. Client Components) but much better performance

#### FastAPI (Backend)
- **Why:** Automatic API docs (Swagger UI at `/docs`), native async support, Pydantic integration for request/response validation, fastest Python web framework
- **Alternative considered:** Django REST Framework — heavier, more opinionated, slower
- **Trade-off:** Less "batteries included" than Django but much more flexible

#### SQLite (Database)
- **Why:** Single-user local app — no need for a server database. SQLite is a file, which makes the whole app portable. WAL mode enables concurrent reads during background writes.
- **Alternative considered:** PostgreSQL — overkill for a single-user local tool
- **Trade-off:** Cannot scale to multiple users without a full migration to PostgreSQL

#### SQLAlchemy + Alembic (ORM + Migrations)
- **Why:** SQLAlchemy provides a clean Pythonic interface to the DB. Alembic handles schema changes safely — you can add/remove columns without losing data.
- **Key decision:** Never used `Base.metadata.create_all()` in production — always Alembic migrations
- **Why this matters:** `create_all()` skips changes to existing tables — you'd silently lose new columns

#### Pydantic v2 (Data Validation)
- **Why:** Every piece of data entering and leaving the API is validated against a schema. LLM responses (which can be unpredictable) are parsed and validated before touching the database.
- **Key use:** If the AI returns malformed JSON or missing fields, Pydantic catches it before any database write happens

#### OpenRouter (LLM Provider)
- **Why:** Free tier gives 50 requests/day with access to powerful models. Single API key works for multiple models.
- **Primary model:** `google/gemma-4-31b-it:free` — 256K context, multimodal (handles images for receipt OCR)
- **Fallback model:** `openai/gpt-oss-120b:free` — tried automatically if primary is unavailable (503)
- **Trade-off:** 50 requests/day is very tight — shaped the entire architecture (see Section 8)

#### rapidfuzz (Fuzzy String Matching)
- **Why:** Merchant names in bank statements are inconsistent — "SWIGGY*ORDER" vs "SWIGGY INDIA" vs "SWIGGY TECHNOLOGIES" should all map to the same merchant
- **How it works:** `token_sort_ratio` compares sorted word tokens, not character positions — handles word-order variations
- **Feature-specific thresholds:**
  - Recurring detection: 85% similarity
  - Restaurant grouping: 90% (stricter, to avoid false merges)
  - UPI identity merging: 80% (more lenient, handles typos)

#### python-magic (File Validation)
- **Why:** Validates files by their actual binary content (magic bytes), not just the file extension
- **Security reason:** A user could rename a `.exe` to `.pdf` — extension-based checking would accept it. Magic bytes reveal the truth.
- **Example:** PDF files always start with `%PDF-` in the first 4 bytes

#### holidays (Python library)
- **Why:** Provides accurate Indian festival dates (Diwali, Holi, Eid, Christmas, etc.) including lunar calendar holidays that change year-to-year
- **Use case:** Seasonal spike detection — if spending jumps 50% above average in October, and Diwali is in October, the app correctly labels it "Diwali spending spike" instead of an anomaly

---

## 5. ARCHITECTURE DEEP DIVE

### System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                        User's Browser                        │
│  ┌───────────────┐  ┌──────────────┐  ┌───────────────────┐ │
│  │  Next.js SSR  │  │ React Client │  │   ChatPanel       │ │
│  │  (page.tsx)   │  │ Components   │  │   (persistent)    │ │
│  └───────┬───────┘  └──────┬───────┘  └────────┬──────────┘ │
└──────────┼────────────────┼───────────────────┼─────────────┘
           │                │                   │
           │         HTTP (localhost:3000 → 8000)│
           │                │                   │
┌──────────▼────────────────▼───────────────────▼─────────────┐
│                     FastAPI Backend (:8000)                   │
│  /api/v1/[domain]                                            │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐   │
│  │documents │ │transact- │ │ budget   │ │  insights    │   │
│  │ router   │ │ions      │ │ router   │ │  router      │   │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └──────┬───────┘   │
│       │             │            │               │           │
│  ┌────▼─────────────▼────────────▼───────────────▼───────┐  │
│  │                    Services Layer                      │  │
│  │  document_parser  categorizer  budget_service          │  │
│  │  recurring_detector  trend_insights  chat_service      │  │
│  │  savings_planner  restaurant_analytics  habit_insights │  │
│  └────────────────────────────┬───────────────────────────┘  │
│                               │                              │
│  ┌────────────────────────────▼───────────────────────────┐  │
│  │            SQLite Database (WAL mode)                  │  │
│  │  transactions  categories  documents  budget_goals     │  │
│  │  recurring_groups  savings_goals  chat_messages        │  │
│  │  merchant_identities  app_settings  savings_plans      │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │         OpenRouter Client (LLM, 6 prompts only)      │   │
│  │  Primary: google/gemma-4-31b-it:free                 │   │
│  │  Fallback: openai/gpt-oss-120b:free                  │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

### Request Lifecycle

1. **User action in browser** → Next.js Client Component calls `lib/api.ts`
2. **`lib/api.ts`** → typed `fetch()` to `http://localhost:8000/api/v1/[endpoint]`
3. **FastAPI router** → validates request via Pydantic schema → calls service function
4. **Service function** → queries SQLAlchemy ORM → returns ORM objects
5. **Router** → serializes to Pydantic response schema → returns JSON
6. **Client component** → updates React state → re-renders UI

### Background Processing (Document Upload)

```
POST /documents/upload
  │
  ├─ Immediate response: { id, status: "pending" }  ← User sees upload confirmation instantly
  │
  └─ BackgroundTask starts:
       ├─ Determine file type (python-magic)
       ├─ CSV/XLSX → spreadsheet_parser (sync, fast, no LLM)
       └─ PDF/image → document_parser (async, may call LLM)
            ├─ Update status: "processing"
            ├─ Extract transactions
            ├─ Validate with Pydantic
            ├─ Save to database
            └─ Update status: "done" or "failed"

Frontend polls GET /documents/{id} every 3 seconds until status = "done"
```

---

## 6. DATABASE DESIGN

### All Tables and Their Purpose

#### `transactions` — The Core Table
```sql
id                  INTEGER PRIMARY KEY
document_id         INTEGER FK → documents
date                DATE NOT NULL
transaction_time    TIME (nullable, not all statements have time)
description         TEXT
merchant_detail     TEXT  -- cleaned merchant name (after UPI parsing)
amount              INTEGER NOT NULL  -- PAISE (negative = expense, positive = income/refund)
amount_inr          INTEGER  -- nullable, for non-INR transactions converted to INR
balance_after       INTEGER  -- paise, account balance after this transaction
currency            VARCHAR(3) DEFAULT 'INR'
category_id         INTEGER FK → categories
is_recurring        BOOLEAN DEFAULT false
recurring_group_id  INTEGER FK → recurring_groups (nullable)
mood_tag            ENUM (happy|stressed|bored|necessary|regret) nullable
merchant_identity_id INTEGER FK → merchant_identities (nullable)
confidence_score    FLOAT  -- how confident AI was in categorization (0-1)
created_at          DATETIME
updated_at          DATETIME
```

**Critical design decision:** Amount is stored in **paise (integer)**, never as a float.
- ₹1,234.56 is stored as `123456`
- Why? Float arithmetic has rounding errors. `0.1 + 0.2 = 0.30000000000000004` in Python/JavaScript.
- In financial software, `₹1,234.56 + ₹0.01 must equal ₹1,234.57 exactly` — integer paise guarantees this.

**Sign convention:**
- Expense: `-150000` (₹1,500 debit)
- Income: `+500000` (₹5,000 credit/salary)
- This makes aggregation intuitive: `SUM(amount)` = net cash flow

#### `categories` — Spending Categories
```sql
id           INTEGER PRIMARY KEY
name         VARCHAR  -- "Online Food Delivery (Swiggy, Zomato, etc.)" — used in LLM prompts
slug         VARCHAR  -- "online_food_delivery" — used in API params and URL
short_label  VARCHAR  -- "Food Delivery" — used in charts and pills
type         ENUM (expense|income)
```

**Why three name fields?**
- `name` — Full descriptive name for LLM prompts (needs context to categorize correctly)
- `slug` — URL-safe, no spaces, used in filter params (`/transactions?category_slug=food_delivery`)
- `short_label` — Chart labels have limited space; "Food Delivery" not "Online Food Delivery (Swiggy, Zomato)"

**17 seeded categories:** Groceries, Dining, Online Food Delivery, Transport, Subscriptions, Utilities, Housing, Entertainment, Shopping, Healthcare, Travel, Personal Care, Education, Income, Transfers, Fees, Other

#### `budget_goals` — Monthly Budget per Category
```sql
id                   INTEGER PRIMARY KEY
category_id          INTEGER FK → categories
period               VARCHAR(7)  -- "2025-06" (YYYY-MM format)
base_amount          INTEGER  -- paise, what user set as their budget
rollover_in          INTEGER  -- paise, surplus carried from previous month
effective_amount     INTEGER  -- COMPUTED: base_amount + rollover_in (capped)
warning_threshold_pct FLOAT   -- default 80.0, alert when spend reaches this %
```

**Rollover math:**
```
effective_amount = base_amount + min(rollover_in, base_amount × rollover_cap_multiplier)
```
- `rollover_cap_multiplier` defaults to 1.0 (stored in AppSettings)
- This means rollover can at most double your budget (base + 100% of base)
- Without the cap, someone who doesn't spend in one category could accumulate unlimited rollover

#### `documents` — Uploaded Financial Files
```sql
id                  INTEGER PRIMARY KEY
original_filename   VARCHAR
file_type           ENUM (pdf|image|csv|xlsx)
stored_path         VARCHAR  -- path in storage/uploads/
upload_timestamp    DATETIME
processing_status   ENUM (pending|processing|done|failed|awaiting_confirmation)
error_message       TEXT  -- populated if status=failed
raw_extracted_text  TEXT  -- the raw text extracted before AI parsing
page_count          INTEGER  -- for PDFs
is_scanned          BOOLEAN  -- scanned PDFs need OCR (uses more LLM quota)
transaction_count   INTEGER  -- populated when status=done
```

**`awaiting_confirmation` status:** When a scanned PDF has more than 10 pages, the app warns the user that processing it will use ~10 LLM requests (one per page). The document sits in this status until the user confirms they want to proceed.

#### `recurring_groups` — Detected Subscriptions/Bills
```sql
id                        INTEGER PRIMARY KEY
merchant_normalized_name  VARCHAR  -- cleaned, lowercased merchant name
label                     VARCHAR  -- user-friendly label (e.g., "Netflix Monthly")
average_amount            INTEGER  -- paise, typical charge amount
frequency                 ENUM (weekly|monthly|yearly|irregular)
first_seen_date           DATE
last_seen_date            DATE
status                    ENUM (active|cancel_candidate|cancelled|ignored)
```

#### `savings_goals` — User-Defined Financial Goals
```sql
id                      INTEGER PRIMARY KEY
name                    VARCHAR  -- "Emergency Fund"
goal_type               ENUM (general|seasonal_fund)
target_amount           INTEGER  -- paise, total needed
target_date             DATE     -- when you want to reach the goal
monthly_contribution    INTEGER  -- paise, how much to put aside monthly
saved_so_far            INTEGER  -- paise (0 ≤ saved_so_far ≤ target_amount, validated at API layer)
linked_seasonal_label   VARCHAR  -- for seasonal_fund type (e.g., "Diwali 2025")
status                  ENUM (active|completed|paused)
```

**Collision detection:** If two goals require monthly contributions that together exceed your monthly surplus, the API flags a collision and suggests priority ordering.

### Database Design Principles

| Principle | Implementation | Why |
|-----------|---------------|-----|
| All money as integers | paise (₹×100) everywhere | Eliminates float rounding errors |
| UTC timestamps | All `created_at`/`updated_at` UTC-aware | Consistent across timezones |
| Cascade deletes | FK with `ondelete="CASCADE"` | Delete a document → its transactions auto-delete |
| WAL mode | `PRAGMA journal_mode=WAL` on every connection | Concurrent reads during background writes |
| Singleton settings | AppSettings always id=1 | One user, one settings row |
| No user_id | No auth, single-user design | Known boundary — multi-user needs full migration |

---

## 7. BACKEND

### Service Layer — Where All Logic Lives

#### `openrouter_client.py` — LLM Gateway
```python
# Key behavior:
# 1. Calls primary model (google/gemma-4-31b-it:free)
# 2. On 503 or model_unavailable → automatically retries with fallback model
# 3. On 429 (rate limit) → reads Retry-After header, waits, retries (max 3 attempts)
# 4. All responses → json_repair.py (strips markdown fences) → Pydantic validation
```

**Why a shared client?** All LLM calls go through one place — easy to add logging, rate limiting, or swap providers.

#### `document_parser.py` — File to Transactions

Dispatch logic:
```
file_type = python-magic MIME check (not extension)
    "application/pdf"  → pdf_parser.py
    "image/*"          → image_parser.py
    "text/csv"         → spreadsheet_parser.py
    "application/vnd.openxmlformats..." → spreadsheet_parser.py
```

PDF sub-routing:
```
pdfplumber.extract_text() → has text? → use text (no LLM needed for extraction)
                          → no text? → is_scanned=True
                                     → page_count > MAX_SCANNED_PDF_PAGES (10)?
                                       → status=awaiting_confirmation (user must approve)
                                     → else → pymupdf renders pages to images → LLM vision OCR
```

#### `categorizer.py` — Zero LLM Keyword Matching

```python
# Example keyword rules (simplified):
KEYWORD_MAP = {
    "online_food_delivery": ["swiggy", "zomato", "food panda", "dunzo food"],
    "transport":            ["ola", "uber", "rapido", "metro", "irctc"],
    "groceries":            ["bigbasket", "grofers", "blinkit", "zepto", "more supermarket"],
    "subscriptions":        ["netflix", "spotify", "amazon prime", "hotstar", "youtube premium"],
    # ... 17 categories total
}
```

**Why no LLM?** Keyword matching is instant, free, deterministic, and works for 90%+ of Indian transactions. LLM quota (50/day) is saved for actual extraction and savings planning.

#### `recurring_detector.py` — Subscription Finder

Algorithm:
```
1. Group transactions by normalized merchant name
2. For each group with 2+ transactions:
   a. Compute time intervals between consecutive transactions
   b. Check interval median:
      - ~7 days  → weekly
      - ~30 days → monthly
      - ~365 days → yearly
      - otherwise → irregular
3. If median amount is consistent (±10%) → mark as recurring
4. Fuzzy-match merchant names at 85% threshold to catch "NETFLIX" vs "NETFLIX.COM"
5. Ambiguous clusters (unclear frequency) → send to LLM for labeling
```

#### `budget_service.py` — Budget Enrichment

```python
# What "enrichment" means:
# Raw BudgetGoal from DB: { base_amount: 500000, period: "2025-06" }
# Enriched response adds:
#   actual_spend: SUM(transactions.amount WHERE category=X AND date LIKE '2025-06%')
#   pct_used: actual_spend / effective_amount × 100
#   status: "ok" | "warning" | "over"
#   remaining: effective_amount - actual_spend
```

#### `trend_insights.py` — Pure Math, No LLM

**Lifestyle creep detection:**
```python
# 1. Get monthly total expenses for last N months
# 2. Get monthly total income for last N months
# 3. Fit linear regression (least squares) to each series
# 4. expense_slope > income_slope AND expense_slope > 0 → creep_detected = True
# 5. Return slope values in paise/month (user sees "your expenses grow ₹1,200/month faster than income")
```

**Seasonal spike detection:**
```python
# 1. Compute 12-month rolling average monthly spend
# 2. For each month: if spend > avg × 1.5 → "spike" (50% above average)
# 3. Check if spike month overlaps any Indian holiday (holidays library)
# 4. Label: "Diwali 2024 Spending Spike (+73% vs average)"
```

---

## 8. LLM / AI INTEGRATION

### The Hard Constraint: 50 Requests/Day

OpenRouter's free tier allows 50 LLM requests per day. This isn't just a technical note — **it is the single most important architectural constraint** that shaped the entire backend.

**Everything built around this constraint:**

| Feature | LLM Used? | Why |
|---------|-----------|-----|
| CSV/Excel parsing | NO | Pandas auto-detects headers |
| PDF text extraction | NO | pdfplumber reads text directly |
| Scanned PDF OCR | YES | Must send image to LLM vision |
| Transaction categorization | NO | Keyword matching |
| Recurring detection (clear cases) | NO | Interval math |
| Recurring labeling (ambiguous) | YES | Small batch |
| Budget suggestions | YES | One call per session |
| Savings plan generation | YES | One call, cached |
| Chart data | NO | All pure SQL |
| Analytics (lifestyle creep, etc.) | NO | All deterministic math |
| AI Chat | YES | One call per message |

### The 6 LLM Prompts

**Prompt 1: EXTRACTION_PROMPT**
- Input: Raw text from bank statement PDF or image
- Output: JSON array of transactions `[{ date, description, amount, type, balance_after }]`
- When used: Scanned PDFs, receipt images, CSVs with unrecognizable headers

**Prompt 2: CATEGORIZATION_PROMPT**
- Input: Batch of up to ~100 transaction descriptions
- Output: JSON array `[{ transaction_id, category_slug, confidence }]`
- When used: Only when keyword matching fails for a transaction
- Note: Batched — never one call per transaction

**Prompt 3: BUDGET_SUGGESTION_PROMPT**
- Input: Last 3 months of spending per category
- Output: JSON array `[{ category_slug, suggested_amount, rationale }]`
- When used: Budget wizard "Get AI suggestions" button (results cached in session)

**Prompt 4: BUDGET_EXPLAIN_PROMPT**
- Input: Category name, current spend %, historical pattern
- Output: 2-3 sentence explanation of why user is over/under budget
- When used: User clicks "Why?" on a budget card

**Prompt 5: RECURRING_LABEL_PROMPT**
- Input: Cluster of transactions with ambiguous pattern
- Output: `{ is_recurring, label, frequency, confidence }`
- When used: When interval math can't determine if something is truly recurring

**Prompt 6: SAVINGS_PLAN_PROMPT**
- Input: Last 6 months income/expenses/categories, current goals
- Output: Nested JSON with summary, recommendations (per-category with ₹ amounts), suggested budgets, projected savings
- When used: "Generate Savings Plan" button (result cached in DB — not regenerated on every view)

### LLM Response Safety

Every AI response goes through:
```
Raw LLM text
    ↓
json_repair.py
  - Strip ```json ... ``` markdown fences
  - Fix common JSON errors (trailing commas, unquoted strings)
  - Return valid JSON string
    ↓
Pydantic schema validation
  - If schema mismatch → raise error (don't save bad data to DB)
    ↓
Database write (only if validation passes)
```

### Fallback Model Strategy

```python
try:
    response = call_openrouter(model=PRIMARY_MODEL, ...)
except ModelUnavailableError:  # 503 or "model_unavailable"
    response = call_openrouter(model=FALLBACK_MODEL, ...)
```

This means if `google/gemma-4-31b-it:free` is down (common on free tiers), `openai/gpt-oss-120b:free` automatically takes over — transparent to the user.

---

## 9. FRONTEND

### Page Structure (Next.js App Router)

```
app/
├── layout.tsx          ← Sidebar + ChatPanel + GlowBackground (mounted ONCE, persist across navigation)
├── page.tsx            ← Dashboard (/)
├── upload/page.tsx     ← File Upload
├── budget/
│   ├── page.tsx        ← Server component (SSR fetch of budget data)
│   └── BudgetClient.tsx ← Client component (user interactions)
├── transactions/
│   ├── page.tsx
│   └── TransactionsClient.tsx
├── subscriptions/
├── insights/
├── savings-plan/
├── goals/
└── settings/
```

**Server vs. Client components:**
- `page.tsx` = Server Component — fetches initial data on server before HTML reaches browser (fast first load)
- `[Feature]Client.tsx` = Client Component — handles all user interactions (form submissions, state changes)

### Design System — "Tactile Cinematic Glass"

```css
/* .glass class — the core visual building block */
.glass {
    background: rgba(255, 255, 255, 0.04);      /* nearly transparent */
    backdrop-filter: blur(34px);                  /* frosted glass blur */
    -webkit-backdrop-filter: blur(34px);
    border: 1px solid rgba(255, 255, 255, 0.16); /* subtle white border */
    border-radius: 20px;
    box-shadow:
        0 32px 80px -22px rgba(0,0,0,0.75),      /* deep drop shadow */
        inset 0 1px 0 rgba(255,255,255,0.12);    /* top-edge specular highlight */
}

.glass::before {                                  /* top-surface sheen */
    content: '';
    position: absolute;
    inset: 0;
    border-radius: inherit;
    background: linear-gradient(135deg, rgba(255,255,255,0.08) 0%, transparent 60%);
    pointer-events: none;
}
```

**Color palette (exactly 7 colors):**
| Color | Hex | Used For |
|-------|-----|---------|
| Purple | `#b79bff` | Primary accent, headings, active nav items |
| Teal | `#26e6c0` | Success states, income, "ok" budget status |
| Coral | `#ff9a63` | Warning states, food categories |
| Amber | `#ffc862` | Warning budget status, alerts |
| Red | `#ef4444` | Over-budget, danger states |
| Blue | `#60a5fa` | Info, links |
| Green | `#22c55e` | Positive trends, net savings |

**Typography:**
- `Space Grotesk` — all numbers, KPI headings, amounts
- `Inter` — all body text, labels, descriptions

### Key Components

**`GlassCard`** — Base card component used everywhere
```tsx
// Wraps children in a .glass div with optional glow effect
<GlassCard glow="purple">
  <h2>₹45,230</h2>
  <p>Total this month</p>
</GlassCard>
```

**`ProgressRing`** — SVG circular progress indicator
```tsx
// Used for budget goals and savings goals
<ProgressRing 
  pct={73}           // percentage complete
  status="warning"   // ok | warning | over
  size={80}          // SVG size in px
/>
// Over-budget rings have a pulsing animation (pulse-glow CSS class)
```

**`AmountCell`** — Always uses the shared currency formatter
```tsx
// lib/currency.ts
const fmt = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' });
fmt.format(45230.5);  // → "₹45,230.50"
// Note: en-IN uses Indian number grouping: 1,00,000 not 100,000
```

**`ChatPanel`** — Persistent right sidebar
- Mounted once in `layout.tsx` — doesn't unmount on page navigation
- Stale-while-revalidate caching: shows cached messages instantly, fetches fresh in background
- Uses Server-Sent Events or polling (every 5s when user is actively chatting)

### INR Formatting — Why It Matters

Indian number system groups differently:
- Western: `1,000,000` (comma every 3 digits)
- Indian: `10,00,000` (comma after 3, then every 2 digits = 10 lakh)

`Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })` handles this automatically. The `currency.ts` helper ensures this is applied consistently throughout the app — never hand-rolled formatting.

---

## 10. KEY FEATURES EXPLAINED

### Feature 1: Lifestyle Creep Detection

**What it is:** A mathematical analysis of whether your monthly expenses are growing faster than your income over time.

**How it works:**
1. Fetch last 12 months of income and expense totals
2. Fit a linear regression (least-squares) line to each series
3. Calculate the slope of each line (₹/month)
4. If `expense_slope > income_slope AND expense_slope > 0` → creep detected
5. Report: "Your expenses are growing ₹1,200/month faster than your income"

**Why it's valuable:** Most people notice lifestyle creep too late — only when savings drop. A slope analysis catches it early.

**Interview talking point:** "I implemented this as pure SQL aggregation + Python linear algebra — no LLM needed. The slope is calculated using `numpy.polyfit` on the monthly total arrays."

### Feature 2: Mood Tagging

**What it is:** Users can tag each transaction with an emotion: happy / stressed / bored / necessary / regret.

**How it works:**
- `mood_tag` is an optional enum column on the `transactions` table
- Users click a badge in the transactions list to assign a tag
- `PATCH /transactions/{id}` with `{ mood_tag: "stressed" }` updates it
- The Insights page aggregates by mood: "₹12,000 spent when stressed (42 transactions)"

**Why it's valuable:** It reveals emotional spending patterns — a user might find they spend most on food delivery when stressed, or on shopping when bored.

### Feature 3: Budget Rollover

**The problem:** If you budget ₹5,000 for groceries in May but only spend ₹3,200, what happens to the ₹1,800 surplus?

**The rollover system:**
```
June's effective budget = June's base_amount + May's surplus (capped)
                        = ₹5,000 + min(₹1,800, ₹5,000 × 1.0)
                        = ₹5,000 + ₹1,800
                        = ₹6,800
```

**The cap:** Without `rollover_cap_multiplier`, a user who doesn't spend in a category for 6 months could accumulate ₹30,000 rollover — effectively rendering the budget meaningless. The cap (default: 100% of base) limits rollover to at most one extra month's budget.

**The `rollover_cap_multiplier` in AppSettings:** User can tune this. Set to 0.5 → rollover capped at 50% of base. Set to 2.0 → rollover can be up to 200% of base.

### Feature 4: UPI Narration Parsing

**The problem:** Indian bank statements show UPI transactions as cryptic strings:
```
UPI/CR/123456789/SWIGGY ORDER/SWIGGY TECHNOLOGIES PVT LTD/OKAXIS/ref123
```

**The parsing:** The app extracts just "Swiggy" as the merchant name, which then matches the "online_food_delivery" keyword category.

**How:** Regex pattern `UPI[/-][A-Z]+[/-][\d]+[/-]([A-Z\s]+)[/-]` extracts the merchant name segment.

### Feature 5: No-Spend Streak Tracking

**What it is:** Counts consecutive days where you made zero transactions (no spending).

**How:**
1. Query all transaction dates in last 90 days
2. Build a set of "spending days"
3. Walk backwards from today counting days not in that set = current streak
4. Find the longest run of non-spending days in history = longest streak ever

**The gamification angle:** Displayed as a calendar heatmap — green days (no spend) vs. red (spent). Encourages users to maintain streaks.

### Feature 6: Goal Collision Detection

**The problem:** If your monthly surplus is ₹8,000 but you have:
- Goal 1: Emergency Fund — ₹5,000/month
- Goal 2: Europe Vacation — ₹4,000/month

Total required: ₹9,000 > ₹8,000 surplus = **collision**

**How the API detects this:**
```python
# /goals/collisions endpoint
monthly_surplus = recent_avg_income - recent_avg_expense
total_goal_contributions = SUM(goal.monthly_contribution for active goals)
if total_goal_contributions > monthly_surplus:
    # Flag collisions, sort goals by target_date (soonest deadline first)
```

**The response:** Shows a Gantt-style timeline of all goals, with collision zones highlighted in red.

---

## 11. SECURITY AND VALIDATION

### File Upload Security

**MIME type validation (not extension):**
```python
# python-magic reads actual file bytes
import magic
mime = magic.from_file(path, mime=True)
# Accepts: application/pdf, image/jpeg, image/png, image/heic, text/csv, application/vnd.openxmlformats...
# Rejects: everything else (including .exe renamed to .pdf)
```

**Why this matters:** Extension-based checking is trivially bypassed. Binary magic bytes cannot be faked (the first bytes of a PDF file are always `%PDF-`).

**File size limit:** 15MB max (configurable via `MAX_UPLOAD_MB` env var).

**Storage isolation:** Files stored in `storage/uploads/{uuid}_{original_filename}`. UUID prefix prevents filename collisions and path traversal attacks.

### Input Validation

- All API request bodies validated by Pydantic v2 schemas before any processing
- `saved_so_far` in SavingsGoal: `0 ≤ saved_so_far ≤ target_amount` validated at API layer
- `period` parameter: validated as `YYYY-MM` regex before DB query
- LLM responses validated by Pydantic before DB write (malformed AI output never reaches database)

### CORS Policy

```python
# Only localhost:3000 is allowed (single-user local app)
CORS_ORIGINS = ["http://localhost:3000"]
```

This means the API is completely inaccessible from any other domain — appropriate for a local personal tool.

### No Authentication

**Intentional design decision:** This is a single-user local app. Authentication would add complexity with zero security benefit (the user is the only person who can access `localhost:8000`).

**Known boundary:** If ever deployed to a server for multi-user access, every table needs `user_id` and the auth system needs to be added. This is documented explicitly in CLAUDE.md.

---

## 12. PERFORMANCE DECISIONS

### SQLite WAL Mode

```python
# In database.py — applied to EVERY connection
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
```

**Why WAL?** Default SQLite mode locks the entire database for writes. During document processing (background task writing thousands of transactions), the UI would freeze waiting for the lock. WAL mode allows simultaneous readers and one writer.

### Server-Side Rendering (SSR) for Initial Data

Budget page example:
```tsx
// budget/page.tsx (Server Component)
export default async function BudgetPage() {
  const goals = await serverFetch('/api/v1/budget/goals');  // runs on server
  return <BudgetClient initialGoals={goals} />;             // data arrives with HTML
}
```

**Why:** Without SSR, the browser would: load HTML → load JS → fetch data → render. That's 3 round trips before the user sees anything. With SSR: server fetches data → sends complete HTML. User sees data immediately.

### Background Task for Heavy Processing

```python
# ingest.py router
@router.post("/documents/upload")
async def upload_document(file: UploadFile, background_tasks: BackgroundTasks):
    doc = create_document_record(file)
    background_tasks.add_task(process_document, doc.id)  # non-blocking
    return { "id": doc.id, "status": "pending" }          # immediate response
```

**Why:** PDF/image processing can take 10-30 seconds (LLM call). Blocking the HTTP response would time out. Background task runs concurrently while the API responds immediately.

### Batch LLM Calls for Categorization

```python
# categorizer.py — NEVER one call per transaction
# Instead: batch up to 100 transactions in one prompt
batch = transactions[:100]
prompt = f"Categorize these {len(batch)} transactions: {json.dumps(batch)}"
# 1 LLM call for 100 transactions
```

**Why:** With 50 calls/day, calling once per transaction would exhaust the quota after 50 transactions. Batching is essential.

### Stale-While-Revalidate for Chat History

```python
# chat router
response.headers["Cache-Control"] = "stale-while-revalidate=30"
```

When navigating between pages, the ChatPanel shows previously cached messages instantly, then quietly fetches fresh data in the background. The user never sees a loading spinner for the chat panel.

---

## 13. TESTING STRATEGY

### Backend Tests (pytest)

```bash
cd backend && pytest
pytest tests/test_budget_service.py   # single file
pytest -k "test_rollover"             # single test
```

Key test files:
- `test_budget_service.py` — rollover math, cap multiplier, effective_amount calculation
- `test_document_parser.py` — CSV parsing, field detection, paise conversion
- `test_recurring_detector.py` — frequency detection, fuzzy merchant grouping
- `test_categorizer.py` — keyword matching, confidence scores

### Frontend Tests (Vitest)

```bash
cd frontend && npm run test
```

Unit tests for:
- `currency.ts` — INR formatting edge cases (0, negatives, large numbers)
- `ProgressRing` — renders correct SVG arc for various percentages
- `AmountCell` — displays negative amounts as expenses (red)
- API wrapper functions

### End-to-End Tests (Playwright)

```bash
cd frontend && npm run test:e2e
```

E2E smoke tests:
- Upload a sample CSV → verify transactions appear
- Create a budget goal → verify progress ring shows
- Set a savings goal → verify goal collision detection
- Send a chat message → verify AI responds

---

## 14. CHALLENGES AND HOW YOU SOLVED THEM

### Challenge 1: 50 LLM Requests/Day Is Almost Nothing

**Problem:** Free-tier LLM APIs are severely rate-limited. With a naive implementation, even a single bank statement could exhaust the daily quota.

**Solution:** Architecture designed from scratch around this constraint:
- CSV/Excel parsing: zero LLM calls (pandas handles it)
- Categorization: keyword matching (zero calls); LLM only for genuinely ambiguous cases
- Analytics: 100% deterministic math (zero calls)
- LLM reserved for: extraction, savings plan, chat, budget suggestions
- All LLM results cached in DB (never re-called for same data)

**Lesson learned:** Constraints force creativity. The deterministic analytics are arguably more reliable than LLM-based ones.

### Challenge 2: Every Bank Statement Format Is Different

**Problem:** HDFC, SBI, ICICI, Axis — each bank has a completely different PDF format for statements. No single parser handles all.

**Solution:** Two-level approach:
1. **Native PDFs:** `pdfplumber` extracts raw text. The LLM then interprets the unstructured text into structured transactions (very flexible — works for any format).
2. **Scanned PDFs:** `pymupdf` renders pages to images. LLM vision reads the image (handles even poorly scanned documents).
3. **CSV/Excel:** `pandas` with auto-detect headers — works for 90% of CSV formats without any LLM.

**Result:** The system handles any bank statement format without format-specific parsers.

### Challenge 3: Float Arithmetic in Financial Calculations

**Problem:** `₹1,234.50 + ₹0.10` might equal `₹1,234.6000000000001` in Python/JavaScript.

**Solution:** Store all amounts as integer paise (×100). Convert to rupees only at API response/display boundary.

```python
# utils/money.py
def rupees_to_paise(rupees: float) -> int:
    return round(rupees * 100)  # round() avoids float precision issues at conversion

def paise_to_rupees(paise: int) -> float:
    return paise / 100
```

**Result:** `123450 + 10 = 123460` (always exact with integers).

### Challenge 4: Inconsistent Merchant Names in Bank Statements

**Problem:** "SWIGGY", "SWIGGY*ORDER", "SWIGGY TECHNOLOGIES", "Swiggy India Pvt Ltd" should all map to the same recurring group.

**Solution:** `rapidfuzz.fuzz.token_sort_ratio` with feature-specific thresholds:
- `token_sort_ratio` sorts words before comparing, so "SWIGGY TECHNOLOGIES" and "TECHNOLOGIES SWIGGY" score 100%
- Threshold 85% catches typos and partial matches without false merges

### Challenge 5: Keeping the Chat Panel Responsive

**Problem:** The ChatPanel is in the root layout and persists across page navigation. When the user navigates, React re-renders the parent but should NOT re-fetch chat history (would cause flicker and wasted requests).

**Solution:** `stale-while-revalidate` caching at the HTTP level. The component shows cached messages instantly on every render, and only fetches fresh data after showing the cached version.

---

## 15. WHAT YOU WOULD DO DIFFERENTLY

These are mature answers that show self-awareness — interviewers love this.

### 1. PostgreSQL Instead of SQLite from Day 1
SQLite is great for a local tool, but if the project evolved to multi-user or server deployment, migrating every table to add `user_id` and switching DB would be painful. Even for single-user, PostgreSQL's `pg_cron` for scheduled tasks and better JSON support would help.

### 2. Redis for Caching LLM Results
Currently LLM results are cached in the SQLite database. A dedicated Redis cache with TTL support would be cleaner — budget suggestions could expire after 24 hours and auto-refresh, rather than requiring manual regeneration.

### 3. Message Queue for Document Processing
Currently background tasks use FastAPI's `BackgroundTasks` (in-process). If the server restarts while a document is processing, the task is lost (the startup recovery hook handles this, but it's a band-aid). A proper message queue (Celery + Redis or BullMQ) would make processing durable.

### 4. More Granular Error Handling in LLM Responses
Currently, if the LLM returns a response that passes JSON parsing but fails Pydantic validation, the entire upload fails. A better design would partially accept the valid transactions and flag the problematic ones.

### 5. Proper TypeScript API Client Generation
Currently `lib/api.ts` is hand-written to match the FastAPI backend. If the backend changes a field name, the frontend breaks at runtime. Using FastAPI's OpenAPI schema + `openapi-typescript` to auto-generate the client would catch these mismatches at build time.

---

## 16. COMMON INTERVIEW QUESTIONS

### "Walk me through what happens when a user uploads a bank statement PDF."

> "The user drags the PDF onto the upload page. The frontend sends it as a multipart/form-data request to `POST /api/v1/documents/upload`. The backend first validates the file using python-magic — checking actual binary content, not the extension. The file is saved to `storage/uploads/` with a UUID prefix. A Document record is created in the database with `status=pending`, and the API returns immediately with the document ID.
>
> A background task then starts. pdfplumber tries to extract text from the PDF. If it extracts text successfully, it's a native PDF — the raw text goes to the LLM with the EXTRACTION_PROMPT, which returns a JSON array of transactions. If pdfplumber finds no text, it's a scanned PDF — pymupdf renders each page to an image, and each image is sent to the LLM as a vision input (one LLM call per page, up to the 10-page limit).
>
> Once transactions are extracted, the categorizer runs keyword matching to assign categories instantly. Then the recurring detector groups similar merchant names using fuzzy matching and identifies patterns. The Document status is updated to `done` with the transaction count. The frontend has been polling `GET /documents/{id}` every 3 seconds and shows the completed transactions when done."

---

### "Why did you choose FastAPI over Django?"

> "For this project, FastAPI was the right choice for three reasons. First, automatic request/response validation through Pydantic — every API input and output is validated against a typed schema, so I never accidentally return a None where the frontend expects a number. Second, native async support — document processing runs in background tasks without blocking the API server. Third, auto-generated API docs at `/docs` that stayed in sync with the actual endpoints (great for development and testing).
>
> Django would have been overkill — its ORM, admin panel, and auth system would add complexity for no benefit in a single-user local tool."

---

### "How did you handle the rate limit on the LLM API?"

> "I designed the entire architecture around the 50 requests/day constraint. The key insight was that most analytics don't need AI at all — lifestyle creep detection is linear regression, seasonal spikes are SQL aggregation compared to averages, restaurant grouping is fuzzy string matching. These run instantly and use zero LLM quota.
>
> The LLM is reserved for only 6 specific tasks: extracting transactions from PDFs and images, categorizing ambiguous transactions in batches (never one per transaction), suggesting budget amounts, generating the monthly savings plan, labeling ambiguous recurring clusters, and the chat interface.
>
> All LLM results are cached in the database. The savings plan doesn't regenerate automatically — the user has to explicitly click 'Regenerate'. This means a typical day's usage is maybe 1-5 LLM calls, well within the 50-request budget."

---

### "How did you prevent floating-point errors in financial calculations?"

> "All monetary amounts in the database are stored as integers in paise — that's rupees multiplied by 100. So ₹1,234.50 is stored as 123450. Addition, subtraction, and comparison of integers is always exact. There's no floating-point representation involved.
>
> The only conversion happens at the API boundary — when returning data to the frontend, we divide by 100 to get rupees. The `money.py` utility uses `round()` at this conversion point to handle the one unavoidable float operation: `round(rupees * 100)` when inserting user-entered amounts.
>
> On the frontend, all display goes through a single `currency.ts` helper using `Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })` — so ₹ symbol, Indian grouping (10,00,000 not 1,000,000), and 2 decimal places are always correct."

---

### "How does your recurring transaction detection work?"

> "There are two layers. First, fuzzy merchant name grouping: I normalize merchant names (lowercase, strip special characters) and use rapidfuzz's `token_sort_ratio` with an 85% threshold to group similar names. This handles variations like 'NETFLIX.COM', 'NETFLIX INDIA', 'NETFLIX SUBSCRIPTION' all mapping to one group.
>
> Second, frequency detection: once I have a merchant group, I look at the time intervals between consecutive transactions. If the median interval is approximately 7 days, it's weekly; ~30 days, monthly; ~365 days, yearly. I also check that the amounts are consistent (within ±10%) — a merchant you pay different amounts each time is likely not a subscription.
>
> For genuinely ambiguous cases — irregular intervals or widely varying amounts — I send those clusters to the LLM for labeling. This uses a small fraction of the daily quota and handles edge cases that pure math can't."

---

### "Explain your database schema design choices."

> "The most important decision was storing all money as integer paise to avoid floating-point errors. A close second was the three-field Category design: `name` for LLM prompts (descriptive), `slug` for API params (URL-safe), and `short_label` for chart labels (short). Without the slug, API endpoints like `/transactions?category=Online Food Delivery (Swiggy, Zomato, etc.)` would be broken.
>
> I used SQLite with WAL mode — WAL allows concurrent reads during background writes, which is critical because document processing writes thousands of transactions while the UI is still polling for status.
>
> I used Alembic for all migrations instead of `create_all()` in production. `create_all()` is great for development but silent on existing tables — if you add a column, it does nothing. Alembic generates proper ALTER TABLE statements and maintains a version history.
>
> The AppSettings singleton (always id=1) is a common pattern for single-user apps where settings are global. The budget rollover cap multiplier lives here — it's a user-tunable parameter, not a hardcoded constant."

---

### "What is lifestyle creep and how did you detect it?"

> "Lifestyle creep is when your spending gradually increases over time as your income rises — you upgrade your phone, eat at better restaurants, take more vacations — but you don't realize your expenses are growing until your savings suddenly drop.
>
> In the app, I detect it mathematically: I fetch the last 12 months of monthly income totals and monthly expense totals. I fit a linear regression line (least-squares) to each series. The slope of the expense line tells me how much expenses grow per month; the slope of the income line tells me income growth. If the expense slope is greater than the income slope, and both are positive, lifestyle creep is detected.
>
> I report it in user-friendly terms: 'Your expenses are growing ₹1,200/month faster than your income — at this rate, your savings will decrease by ₹14,400 over the next year.' This gives the user a concrete number to act on, not just a vague warning."

---

### "How is the AI chat contextually aware of the user's finances?"

> "Before calling the LLM for a chat message, I build a context block that includes: the current month's budget status per category (how much is budgeted vs. spent, and whether any categories are over budget), the top spending categories for the last 90 days ranked by amount, the latest savings plan summary and recommendations, and any behavioral flags like 'lifestyle creep detected' or 'active goal collision'.
>
> This context is injected into the system prompt. The LLM responds as if it has been briefed on the user's actual financial situation. Conversation history is kept for the last 10 turns, giving the AI enough context to answer follow-up questions like 'You mentioned I overspend on food — which restaurants specifically?'
>
> The chat history is stored in the database, so conversations persist across sessions. This also lets the savings plan reference 'as we discussed earlier' when the user re-opens the app."

---

### "Why no user authentication?"

> "This was a deliberate architectural decision. SpendLens is designed as a single-user local app — you run it on your own machine and access it at localhost:3000. There's nobody else who can access localhost:8000 from outside your machine.
>
> Adding authentication would mean: a login form, password hashing, JWT tokens, session management, refresh token rotation, and all the surface area for auth bugs. For zero security benefit, since the only person who can reach the app is sitting in front of the computer running it.
>
> The trade-off is documented: if this ever needed to become a multi-user or server-hosted app, every database table would need a `user_id` column and a full auth system would need to be added. That's a known, conscious boundary in the design."

---

## 17. DATA FLOW WALKTHROUGHS

### Upload a PDF Bank Statement

```
1. User drags PDF onto /upload page

2. Frontend: react-dropzone captures file
   → validate: client-side size check (max 15MB)
   → POST /api/v1/documents/upload (multipart/form-data)

3. Backend ingest.py:
   → python-magic validates MIME type ("application/pdf" ✓)
   → save file: storage/uploads/{uuid}_{filename}
   → INSERT INTO documents (status='pending', file_type='pdf')
   → Response: { id: 42, status: "pending" }
   → BackgroundTask: process_document(doc_id=42)

4. Frontend: starts polling GET /api/v1/documents/42 every 3s

5. Background processing:
   → UPDATE documents SET status='processing' WHERE id=42
   → pdfplumber.open(file_path)
   → extract_text() → returns text? YES (native PDF)
   → LLM call 1: EXTRACTION_PROMPT + raw_text
   → LLM returns: [{"date":"2025-06-01","description":"Swiggy Order","amount":-450,"type":"expense"}...]
   → json_repair.py strips markdown fences
   → Pydantic ExtractedItem validates each item
   → Convert amounts: -450 → paise: -45000
   → INSERT INTO transactions (42 rows, category_id=NULL)
   → categorizer.run(doc_id=42):
      for each transaction:
        keyword_match("swiggy") → category_slug="online_food_delivery"
        UPDATE transactions SET category_id=3
   → recurring_detector.scan(doc_id=42):
      group by merchant_normalized_name
      find interval patterns
      UPDATE transactions SET is_recurring=True for matches
   → UPDATE documents SET status='done', transaction_count=42

6. Frontend polls → status='done'
   → navigate to /transactions?document_id=42
   → displays 42 categorized transactions
```

### Generate Budget via AI Suggestions

```
1. User opens /budget → clicks "Get AI Suggestions"

2. Frontend: POST /api/v1/budget/suggest?months=3

3. Backend budget.py router:
   → query: SELECT category_id, SUM(ABS(amount)) FROM transactions
             WHERE date >= 3 months ago GROUP BY category_id
   → build spending_summary: { groceries: 1250000, dining: 890000, ... }
   → LLM call: BUDGET_SUGGESTION_PROMPT + spending_summary
   → LLM returns: [{ category_slug: "groceries", suggested_amount: 1500000, rationale: "..." }...]
   → validate with Pydantic
   → return BudgetSuggestion[]

4. Frontend BudgetClient.tsx:
   → renders suggestion cards with AI rationale
   → user adjusts sliders (manual override)
   → clicks "Save All Budgets"
   → for each category: POST /api/v1/budget/goals { category_id, period, base_amount }
   → UI updates with progress rings (all at 0% since new period)
```

### Chat Message: "Am I overspending on food?"

```
1. User types in ChatPanel → Send

2. Frontend: POST /api/v1/chat/messages { content: "Am I overspending on food?" }

3. Backend chat_service.py:
   → INSERT INTO chat_messages (role='user', content='Am I overspending on food?')
   → Build context:
       budget_status = get_budget_enriched(period='2025-06')
       food_categories = ["online_food_delivery", "dining", "groceries"]
       for each: { budgeted: 500000, spent: 720000, pct: 144, status: "over" }
       top_merchants = ["Swiggy ₹12,400", "Zomato ₹8,900", "Barbeque Nation ₹5,200"]
       last_10_messages = SELECT * FROM chat_messages ORDER BY created_at DESC LIMIT 10
   → Assemble system prompt:
       "You are a personal finance assistant. User's current month data:
        - Online Food Delivery: budgeted ₹5,000, spent ₹7,200 (144% - OVER BUDGET)
        - Dining: budgeted ₹3,000, spent ₹2,800 (93% - WARNING)
        - Top food merchants: Swiggy ₹12,400, Zomato ₹8,900..."
   → LLM call: CHAT_SYSTEM + context + conversation_history + user_message
   → LLM returns: "Yes, you're significantly overspending on food delivery this month..."
   → INSERT INTO chat_messages (role='assistant', content='...')
   → Response: { assistant_response: "...", role: "assistant" }

4. Frontend: appends message to chat, scrolls to bottom
```

---

## 18. API REFERENCE CHEAT SHEET

### Document Management
| Method | URL | Purpose |
|--------|-----|---------|
| POST | `/api/v1/documents/upload` | Upload bank statement |
| GET | `/api/v1/documents` | List all uploaded documents |
| GET | `/api/v1/documents/{id}` | Check processing status |
| POST | `/api/v1/documents/{id}/retry` | Retry failed processing |

### Transactions
| Method | URL | Purpose |
|--------|-----|---------|
| GET | `/api/v1/transactions` | List/filter transactions |
| GET | `/api/v1/transactions/{id}` | Single transaction detail |
| PATCH | `/api/v1/transactions/{id}` | Update category, mood tag |

### Budget
| Method | URL | Purpose |
|--------|-----|---------|
| GET | `/api/v1/budget/goals?period=2025-06` | List goals with spend data |
| POST | `/api/v1/budget/goals` | Create/upsert budget goal |
| PATCH | `/api/v1/budget/goals/{id}` | Update goal amount |
| DELETE | `/api/v1/budget/goals/{id}` | Delete goal |
| POST | `/api/v1/budget/rollover` | Apply rollover from previous month |
| GET | `/api/v1/budget/suggest?months=3` | AI-suggested budgets |

### Dashboard
| Method | URL | Purpose |
|--------|-----|---------|
| GET | `/api/v1/dashboard/summary` | This month's income/expense/net |
| GET | `/api/v1/dashboard/trends?months=6` | Multi-month trend data |
| GET | `/api/v1/dashboard/people` | Merchant/people analytics |

### Insights
| Method | URL | Purpose |
|--------|-----|---------|
| GET | `/api/v1/insights/restaurants` | Restaurant spend analytics |
| GET | `/api/v1/insights/lifestyle-creep` | Lifestyle creep detection |
| GET | `/api/v1/insights/seasonal-spikes` | Festival spending spikes |
| GET | `/api/v1/insights/heatmap` | Daily spend heatmap |
| GET | `/api/v1/insights/timing` | Day-of-week & hour analytics |
| GET | `/api/v1/insights/no-spend-streak` | Current & longest streak |
| GET | `/api/v1/insights/mood-spend` | Spending by mood tag |
| GET | `/api/v1/insights/roundup-savings` | Round-up savings scenario |
| GET | `/api/v1/insights/cost-per-meal` | Delivery vs. home cooking |

### Goals & Savings
| Method | URL | Purpose |
|--------|-----|---------|
| GET | `/api/v1/goals` | List savings goals |
| POST | `/api/v1/goals` | Create savings goal |
| PATCH | `/api/v1/goals/{id}` | Update goal (including saved_so_far) |
| DELETE | `/api/v1/goals/{id}` | Delete goal |
| GET | `/api/v1/goals/collisions` | Detect competing goals |
| GET | `/api/v1/savings-plan` | Get latest AI savings plan |
| POST | `/api/v1/savings-plan/generate` | Force regenerate plan |

### Chat & Settings
| Method | URL | Purpose |
|--------|-----|---------|
| GET | `/api/v1/chat/messages` | Conversation history |
| POST | `/api/v1/chat/messages` | Send message, get AI response |
| GET | `/api/v1/settings` | User preferences |
| PATCH | `/api/v1/settings` | Update preferences |
| GET | `/api/v1/export/transactions` | Download transactions (CSV/JSON) |
| GET | `/api/v1/health` | Server health check |

---

## 19. NUMBERS TO REMEMBER

| Metric | Value |
|--------|-------|
| **LLM requests/day (limit)** | 50 |
| **LLM prompt templates** | 6 |
| **Categories** | 17 |
| **Database tables** | 9 core |
| **API endpoints** | 40+ |
| **Pages** | 9 |
| **Charts/visualizations** | 29 |
| **Reusable UI components** | 20+ |
| **Frontend lines of code** | ~3,000 TypeScript/TSX |
| **Backend lines of code** | ~2,686 Python (services alone) |
| **Fuzzy match thresholds** | 85% recurring, 90% restaurants, 80% identity |
| **Scanned PDF page limit** | 10 pages (before quota warning) |
| **Max file upload size** | 15 MB |
| **Rollover cap (default)** | 100% of base amount |
| **Budget warning threshold** | 80% of budget used |
| **LLM context window** | 256K tokens (Gemma 4 31B) |
| **Chat history kept** | 10 turns + 2K token summary |
| **Seasonal spike threshold** | 50% above 12-month average |
| **Supported file formats** | PDF, CSV, XLSX, JPEG, PNG, HEIC |
| **Primary LLM model** | google/gemma-4-31b-it:free |
| **Fallback LLM model** | openai/gpt-oss-120b:free |
| **Backend port** | 8000 |
| **Frontend port** | 3000 |
| **Currency stored as** | Integer paise (₹ × 100) |
| **Database** | SQLite with WAL mode |

---

*End of SpendLens Interview Preparation Guide*
