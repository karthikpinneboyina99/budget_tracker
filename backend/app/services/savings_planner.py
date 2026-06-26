import json
import logging
from collections import defaultdict
from datetime import date, timedelta
from sqlalchemy.orm import Session
from pydantic import BaseModel, field_validator

from app.models.transaction import Transaction
from app.models.category import Category
from app.models.recurring import RecurringGroup
from app.models.budget import BudgetGoal
from app.models.savings import SavingsPlan
from app.services.trend_insights import get_lifestyle_creep, get_seasonal_spikes

logger = logging.getLogger(__name__)

_INR = 100  # paise per rupee


# ── LLM response schema ───────────────────────────────────────────────────────

class _Recommendation(BaseModel):
    category: str
    action: str
    rationale: str
    estimated_monthly_savings: float  # INR from LLM


class _BudgetLine(BaseModel):
    category: str
    current_spend: float   # INR
    suggested_budget: float  # INR


class _BudgetRecapLine(BaseModel):
    category: str
    budgeted: float   # INR
    actual: float     # INR
    variance: float   # INR
    note: str


class SavingsPlanLLMSchema(BaseModel):
    summary: str
    recommendations: list[_Recommendation]
    suggested_monthly_budget: list[_BudgetLine]
    budget_recap: list[_BudgetRecapLine]
    projected_total_monthly_savings: float  # INR
    closing_note: str = ""

    @field_validator("recommendations", "suggested_monthly_budget", "budget_recap", mode="before")
    @classmethod
    def ensure_list(cls, v):
        return v if isinstance(v, list) else []


# ── helpers ───────────────────────────────────────────────────────────────────

def _eff_amount(tx: Transaction) -> int:
    return tx.amount if tx.currency == "INR" else (tx.amount_inr or 0)


def _last_n_months(n: int = 3) -> list[str]:
    today = date.today()
    months = []
    for i in range(n, 0, -1):
        d = date(today.year, today.month, 1) - timedelta(days=32 * i)
        months.append(d.strftime("%Y-%m"))
    return months


def _build_spending_summary(db: Session, n_months: int = 3) -> list[dict]:
    periods = set(_last_n_months(n_months))
    txs = (
        db.query(Transaction, Category)
        .join(Category, Transaction.category_id == Category.id, isouter=True)
        .filter(
            Transaction.amount < 0,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )

    cat_totals: dict[str, dict] = defaultdict(lambda: {"monthly": defaultdict(int), "name": "Unknown"})
    for tx, cat in txs:
        period = tx.date.strftime("%Y-%m")
        if period not in periods:
            continue
        name = cat.name if cat else "Other"
        cat_totals[name]["monthly"][period] += abs(_eff_amount(tx))
        cat_totals[name]["name"] = name

    result = []
    for name, data in cat_totals.items():
        monthly_vals = list(data["monthly"].values())
        avg = sum(monthly_vals) // len(monthly_vals) if monthly_vals else 0
        result.append({
            "category": name,
            "monthly_avg_inr": round(avg / _INR, 2),
            "last_3m_total_inr": round(sum(monthly_vals) / _INR, 2),
        })
    result.sort(key=lambda x: x["last_3m_total_inr"], reverse=True)
    return result


def _build_recurring_summary(db: Session) -> list[dict]:
    groups = db.query(RecurringGroup).filter(RecurringGroup.status == "active").all()
    return [
        {
            "label": g.label or g.merchant_normalized_name,
            "frequency": g.frequency,
            "avg_amount_inr": round(g.average_amount / _INR, 2),
        }
        for g in groups
    ]


def _build_budget_targets(db: Session) -> list[dict]:
    today = date.today()
    period = today.strftime("%Y-%m")
    goals = db.query(BudgetGoal, Category).join(
        Category, BudgetGoal.category_id == Category.id, isouter=True
    ).filter(BudgetGoal.period == period).all()

    return [
        {
            "category": cat.name if cat else "Unknown",
            "target_inr": round(goal.effective_amount / _INR, 2),
        }
        for goal, cat in goals
    ]


def _build_flags(db: Session) -> list[str]:
    flags = []
    try:
        creep = get_lifestyle_creep(db)
        if creep.get("creep_detected"):
            rate = creep.get("monthly_expense_growth_rate", 0)
            flags.append(f"lifestyle_creep_detected: true (monthly growth rate {rate:.1%})")
    except Exception:
        pass
    try:
        spikes = get_seasonal_spikes(db)
        if spikes.get("spikes"):
            latest = spikes["spikes"][-1]
            flags.append(f"recent_seasonal_spike: {latest['label']} (+{latest['spike_pct']}%)")
    except Exception:
        pass
    return flags


# ── main function ─────────────────────────────────────────────────────────────

def generate_plan(db: Session) -> SavingsPlan:
    """Generate a savings plan locally — no LLM, based on actual spend data."""
    spending = _build_spending_summary(db)
    recurring = _build_recurring_summary(db)
    budget_targets = _build_budget_targets(db)
    flags = _build_flags(db)

    periods = _last_n_months(3)
    period_start = date(int(periods[0][:4]), int(periods[0][5:]), 1)
    today = date.today()

    # Income total
    total_income_paise = 0
    income_txs = (
        db.query(Transaction)
        .filter(
            Transaction.amount > 0,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )
    for tx in income_txs:
        period = tx.date.strftime("%Y-%m")
        if period in set(periods):
            total_income_paise += _eff_amount(tx)

    total_expenses_paise = sum(int(s["last_3m_total_inr"] * _INR) for s in spending)

    # Build recommendations: suggest 10% cut on top 3 expense categories
    top_spend = sorted(spending, key=lambda s: s["last_3m_total_inr"], reverse=True)[:5]
    recommendations = []
    projected_savings_paise = 0
    for s in top_spend:
        saving = int(s["last_3m_total_inr"] * _INR * 0.1 / 3)  # 10% monthly saving
        projected_savings_paise += saving
        recommendations.append({
            "category": s["category"],
            "action": f"Reduce {s['category']} spending by 10%",
            "rationale": f"You spent ₹{s['last_3m_total_inr']:.0f} over 3 months — trimming 10% saves ₹{saving/100:.0f}/month.",
            "estimated_monthly_savings_paise": saving,
        })

    # Budget recap
    budget_recap = []
    for bt in budget_targets:
        actual = next((s["last_3m_total_inr"] / 3 * _INR for s in spending if s["category"] == bt["category"]), 0)
        budgeted = bt["effective_amount_paise"]
        variance = budgeted - int(actual)
        budget_recap.append({
            "category": bt["category"],
            "budgeted_paise": budgeted,
            "actual_paise": int(actual),
            "variance_paise": variance,
            "note": "On track" if variance >= 0 else "Over budget",
        })

    # Suggested budgets: 110% of 3-month average
    suggested_budgets = [
        {
            "category": s["category"],
            "current_spend_paise": int(s["last_3m_total_inr"] / 3 * _INR),
            "suggested_budget_paise": int(s["last_3m_total_inr"] / 3 * _INR * 1.1),
        }
        for s in top_spend
    ]

    avg_monthly_income = total_income_paise / max(len(periods), 1)
    avg_monthly_expenses = total_expenses_paise / max(len(periods), 1)
    monthly_surplus = int(avg_monthly_income - avg_monthly_expenses)

    summary = (
        f"Over the last {len(periods)} months, your average monthly income was "
        f"₹{avg_monthly_income/100:,.0f} and expenses were ₹{avg_monthly_expenses/100:,.0f}, "
        f"leaving a surplus of ₹{monthly_surplus/100:,.0f}. "
        f"Your top expense category is {top_spend[0]['category'] if top_spend else 'unknown'}. "
        + (f"Flags: {', '.join(flags)}." if flags else "")
    )

    plan = SavingsPlan(
        period_start=period_start,
        period_end=today,
        total_income=total_income_paise,
        total_expenses=total_expenses_paise,
        summary_text=summary,
        recommendations=recommendations,
        suggested_monthly_budget=suggested_budgets,
        budget_recap=budget_recap,
        projected_total_monthly_savings=projected_savings_paise,
        raw_llm_response=None,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    logger.info(f"Savings plan generated locally: id={plan.id}")
    return plan


def get_latest_plan(db: Session) -> SavingsPlan | None:
    return (
        db.query(SavingsPlan)
        .order_by(SavingsPlan.generated_at.desc())
        .first()
    )
