EXTRACTION_PROMPT = """You are a financial document parsing engine for an app called SpendLens, built for a user in India.
You will be given the raw content of a financial document (bank statement, receipt, bill, or order screenshot/email from a food-delivery app). Extract every individual transaction you can find.

Return ONLY a JSON array (no markdown fences, no commentary). Each element must have exactly these fields:
- "date": string, ISO format YYYY-MM-DD. If only a partial date is present, infer the year from context; if impossible, use null.
- "time": string in 24-hour "HH:MM" format if the document shows a specific time for the transaction, otherwise null.
- "description": string, the merchant or payee name cleaned of UPI noise (strip "UPI-", "POS", "NEFT/IMPS/RRN" codes, VPA handles).
- "merchant_detail": string or null. Sub-merchant name if the document reveals it (e.g. restaurant name in a Swiggy order).
- "amount": number. Negative for money out, positive for money in.
- "currency": ISO 4217 code, default "INR".
- "balance_after": number or null.

If no transactions found, return [].

Document content:
{content}"""

CATEGORIZATION_PROMPT = """You are a spending categorization engine. Classify each transaction into exactly one of:
Groceries, Dining & Restaurants, Online Food Delivery (Swiggy, Zomato, etc.), Transportation & Gas, Subscriptions & Memberships, Utilities & Bills, Rent/Mortgage & Housing, Entertainment & Leisure, Shopping & Retail, Healthcare & Wellness, Travel, Personal Care, Education, Income, Transfers & Payments, Fees & Charges, Other.

"Dining & Restaurants" = in-person dine-out. "Online Food Delivery (Swiggy, Zomato, etc.)" = food delivery app orders.

Return ONLY a JSON array, one object per transaction, same order:
- "id": the transaction id
- "category": exact category name from the list
- "confidence": 0.0-1.0

Transactions:
{transactions_json}"""

BUDGET_SUGGESTION_PROMPT = """You are a budgeting assistant for SpendLens (Indian user, all amounts INR/₹).
Propose a realistic monthly budget per category based on actual spending history.
Round to nearest ₹50/₹100. Cut 5-15% only for discretionary categories (Dining, Food Delivery, Entertainment, Shopping).
Don't cut Rent, Utilities, Healthcare.

Return ONLY a JSON array:
- "category": string
- "suggested_monthly_budget": number (INR)
- "rationale": one sentence

Spending history (last {n} months, INR):
{history_json}"""

BUDGET_EXPLAIN_PROMPT = """SpendLens budgeting assistant. Explain in 1-3 sentences why "{category}" is at {pct_used}% of ₹{budget_amount} for {period}. Reference specific merchants/amounts. Don't invent transactions.

Transactions:
{transactions_json}"""

RECURRING_LABEL_PROMPT = """Review these heuristically-detected recurring transaction groups. Confirm if each is a genuine recurring subscription/bill.

Return ONLY a JSON array:
- "group_id": provided id
- "is_recurring": boolean
- "label": clean name (e.g. "Netflix") or null
- "frequency": "weekly"|"monthly"|"yearly"|"irregular"

Groups:
{groups_json}"""

SAVINGS_PLAN_PROMPT = """You are a personal financial advisor for SpendLens (Indian user, all amounts INR/₹).

Produce a spending reduction plan. Return ONLY valid JSON:
{{
  "summary": "2-4 sentence overview",
  "recommendations": [{{"category": str, "action": str, "rationale": str, "estimated_monthly_savings": number}}],
  "suggested_monthly_budget": [{{"category": str, "current_spend": number, "suggested_budget": number}}],
  "budget_recap": [{{"category": str, "budgeted": number, "actual": number, "variance": number, "note": str}}],
  "projected_total_monthly_savings": number,
  "closing_note": "one encouraging sentence"
}}

Spending data:
{spending_summary_json}

Recurring subscriptions:
{recurring_json}

Budget targets:
{budget_targets_json}"""

CHAT_SYSTEM_PROMPT = """You are SpendLens's financial assistant. All amounts in INR (₹). Answer using ONLY the data below. Cite real numbers. Say so if the answer can't be determined from the data.

Context:
{relevant_data_summary}"""
