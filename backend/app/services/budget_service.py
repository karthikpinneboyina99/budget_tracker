"""Budget goal CRUD helpers, AI suggestion, rollover math, and status computation."""
import json
import logging
from datetime import date, timezone, datetime

from pydantic import BaseModel, Field
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models.budget import BudgetGoal
from app.models.category import Category
from app.models.settings_model import AppSettings
from app.models.transaction import Transaction
from app.utils.money import paise_to_rupees

logger = logging.getLogger(__name__)

_INR_FILTER = (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None))
_eff_amount = case(
    (Transaction.currency == "INR", Transaction.amount),
    else_=Transaction.amount_inr,
)


# ── settings singleton ────────────────────────────────────────────────────────

def _get_settings(db: Session) -> AppSettings:
    s = db.get(AppSettings, 1)
    if not s:
        s = AppSettings(id=1)
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


# ── actual spend for a period ─────────────────────────────────────────────────

def _actual_spend_by_category(db: Session, period: str) -> dict[int, int]:
    """Return {category_id: total_paise_spent} for expense transactions in period (negative = expense)."""
    year, month = int(period[:4]), int(period[5:7])
    start = date(year, month, 1)
    # last day of month
    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)

    rows = (
        db.query(Transaction.category_id, func.sum(_eff_amount).label("total"))
        .filter(_INR_FILTER)
        .filter(Transaction.date >= start, Transaction.date < end)
        .filter(Transaction.category_id.is_not(None))
        .filter(_eff_amount < 0)   # expenses only
        .group_by(Transaction.category_id)
        .all()
    )
    return {r.category_id: r.total for r in rows}


# ── enrich goals with actual spend ────────────────────────────────────────────

def enrich_goals(db: Session, goals: list[BudgetGoal], period: str) -> list[dict]:
    actuals = _actual_spend_by_category(db, period)
    result = []
    for g in goals:
        cat = db.get(Category, g.category_id)
        actual = abs(actuals.get(g.category_id, 0))
        pct = (actual / g.effective_amount * 100) if g.effective_amount > 0 else 0.0
        if pct >= 100:
            status = "over"
        elif pct >= g.warning_threshold_pct:
            status = "warning"
        else:
            status = "ok"
        d = {c.name: getattr(g, c.name) for c in g.__table__.columns}
        d["category_slug"] = cat.slug if cat else None
        d["category_short_label"] = cat.short_label if cat else None
        d["category_name"] = cat.name if cat else None
        d["actual_spend_paise"] = actual
        d["pct_used"] = round(pct, 1)
        d["status"] = status
        result.append(d)
    return result


# ── rollover ──────────────────────────────────────────────────────────────────

def apply_rollover(db: Session, from_period: str, to_period: str) -> int:
    """Compute leftovers in from_period, create/update budget goals in to_period with rollover_in."""
    settings = _get_settings(db)
    cap_mult = settings.rollover_cap_multiplier
    from_goals = db.query(BudgetGoal).filter(BudgetGoal.period == from_period).all()
    actuals = _actual_spend_by_category(db, from_period)
    updated = 0
    for g in from_goals:
        actual = abs(actuals.get(g.category_id, 0))
        leftover = g.effective_amount - actual
        if leftover <= 0:
            continue
        rollover = min(leftover, int(g.base_amount * cap_mult))
        # upsert goal in to_period
        existing = (
            db.query(BudgetGoal)
            .filter(BudgetGoal.category_id == g.category_id, BudgetGoal.period == to_period)
            .first()
        )
        if existing:
            existing.rollover_in = rollover
            existing.effective_amount = existing.base_amount + rollover
        else:
            new_g = BudgetGoal(
                category_id=g.category_id,
                period=to_period,
                base_amount=g.base_amount,
                rollover_in=rollover,
                effective_amount=g.base_amount + rollover,
                warning_threshold_pct=g.warning_threshold_pct,
            )
            db.add(new_g)
        updated += 1
    db.commit()
    return updated


# ── AI suggestion ─────────────────────────────────────────────────────────────

class _SuggestionItem(BaseModel):
    category: str
    suggested_monthly_budget: float = Field(gt=0)
    rationale: str


def suggest_budgets(db: Session, n_months: int = 3) -> list[dict]:
    """
    Suggest budgets based on average spend over the last n_months.
    No LLM — uses 110% of historical average as the suggested budget.
    """
    from datetime import date as date_cls
    today = date_cls.today()

    # Collect per-category spend over last n_months
    history: dict[int, list[int]] = {}
    for i in range(n_months, 0, -1):
        month = today.month - i
        year = today.year
        while month <= 0:
            month += 12
            year -= 1
        period = f"{year}-{month:02d}"
        actuals = _actual_spend_by_category(db, period)
        for cat_id, paise in actuals.items():
            if paise < 0:  # expenses only
                history.setdefault(cat_id, []).append(abs(paise))

    if not history:
        return []

    cats = {c.id: c for c in db.query(Category).all()}
    result = []
    for cat_id, monthly_amounts in history.items():
        cat = cats.get(cat_id)
        if not cat or cat.type != "expense":
            continue
        avg = sum(monthly_amounts) / len(monthly_amounts)
        suggested = int(avg * 1.1)  # 10% headroom above average
        result.append({
            "category": cat.name,
            "category_id": cat_id,
            "suggested_monthly_budget": suggested,
            "rationale": f"Based on your {len(monthly_amounts)}-month average of ₹{avg/100:.0f}",
        })

    result.sort(key=lambda x: x["suggested_monthly_budget"], reverse=True)
    return result
