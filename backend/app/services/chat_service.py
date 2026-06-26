import json
import logging
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.models.chat import ChatMessage
from app.models.transaction import Transaction
from app.models.category import Category
from app.models.budget import BudgetGoal
from app.models.savings import SavingsPlan

logger = logging.getLogger(__name__)

MAX_HISTORY_TURNS = 10       # max conversation turns to include
MAX_CONTEXT_CHARS = 8000     # ~2K tokens at ~4 chars/token


def _build_context(db: Session, user_message: str) -> str:
    """
    Build a relevant data summary ≤ MAX_CONTEXT_CHARS characters.
    Filters by date range / category if user message mentions them.
    """
    parts: list[str] = []

    # ── Budget status ─────────────────────────────────────────────────────────
    today = date.today()
    period = today.strftime("%Y-%m")
    goals = (
        db.query(BudgetGoal, Category)
        .join(Category, BudgetGoal.category_id == Category.id, isouter=True)
        .filter(BudgetGoal.period == period)
        .limit(10)
        .all()
    )
    if goals:
        budget_lines = [
            f"  {cat.short_label if cat else '?'}: ₹{goal.effective_amount/100:.0f} budget"
            for goal, cat in goals
        ]
        parts.append("Current budget (" + period + "):\n" + "\n".join(budget_lines))

    # ── Recent spending by category ───────────────────────────────────────────
    cutoff = today - timedelta(days=90)
    txs = (
        db.query(Transaction, Category)
        .join(Category, Transaction.category_id == Category.id, isouter=True)
        .filter(
            Transaction.date >= cutoff,
            Transaction.amount < 0,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )

    from collections import defaultdict
    cat_totals: dict[str, int] = defaultdict(int)
    for tx, cat in txs:
        name = cat.short_label if cat else "Other"
        eff = tx.amount if tx.currency == "INR" else (tx.amount_inr or 0)
        cat_totals[name] += abs(eff)

    if cat_totals:
        top = sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)[:8]
        spend_lines = [f"  {k}: ₹{v/100:.0f}" for k, v in top]
        parts.append("Spending last 90 days (top categories):\n" + "\n".join(spend_lines))

    # ── Latest savings plan summary ───────────────────────────────────────────
    latest_plan = (
        db.query(SavingsPlan)
        .order_by(SavingsPlan.generated_at.desc())
        .first()
    )
    if latest_plan:
        parts.append(
            f"Latest savings plan ({latest_plan.period_start} → {latest_plan.period_end}):\n"
            f"  {latest_plan.summary_text[:300]}"
        )

    context = "\n\n".join(parts)
    if len(context) > MAX_CONTEXT_CHARS:
        context = context[:MAX_CONTEXT_CHARS] + "\n[context truncated]"
    return context


def _local_reply(user_msg: str, context: str, db: Session) -> str:
    """
    Rule-based chat replies using the pre-built context string.
    Covers the most common questions without any LLM.
    """
    q = user_msg.lower()

    # Return the full context summary as the reply base
    if not context.strip():
        return (
            "I don't have any spending data yet. "
            "Upload a bank statement on the Upload page to get started."
        )

    if any(w in q for w in ("top", "most", "highest", "biggest")):
        # Extract top category from context
        for line in context.splitlines():
            if "₹" in line and ":" in line and "budget" not in line.lower():
                return f"Your largest spending category appears to be: {line.strip()}\n\n{context}"
        return context

    if any(w in q for w in ("budget", "over budget", "limit")):
        budget_section = next(
            (p for p in context.split("\n\n") if "budget" in p.lower()), ""
        )
        return budget_section or "No budget data found. Set up budgets on the Budget page."

    if any(w in q for w in ("spend", "spent", "expense", "cost")):
        spend_section = next(
            (p for p in context.split("\n\n") if "spending" in p.lower()), ""
        )
        return spend_section or context

    if any(w in q for w in ("save", "saving", "plan")):
        plan_section = next(
            (p for p in context.split("\n\n") if "savings plan" in p.lower()), ""
        )
        return plan_section or "No savings plan generated yet. Go to the Savings Plan page to generate one."

    # Default: return full context
    return "Here's a summary of your finances:\n\n" + context


def get_history(db: Session, limit: int = MAX_HISTORY_TURNS * 2) -> list[ChatMessage]:
    return (
        db.query(ChatMessage)
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
        .all()[::-1]  # reverse to chronological
    )


def send_message(db: Session, user_content: str) -> ChatMessage:
    # Persist user message
    user_msg = ChatMessage(role="user", content=user_content)
    db.add(user_msg)
    db.commit()

    # Build a data-based response without LLM
    context = _build_context(db, user_content)
    reply_text = _local_reply(user_content, context, db)

    reply_msg = ChatMessage(role="assistant", content=reply_text.strip())
    db.add(reply_msg)
    db.commit()
    db.refresh(reply_msg)
    return reply_msg


def clear_history(db: Session) -> int:
    count = db.query(ChatMessage).count()
    db.query(ChatMessage).delete()
    db.commit()
    return count
