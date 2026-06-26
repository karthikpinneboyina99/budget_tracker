import logging
from datetime import datetime, date, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, case, text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.transaction import Transaction
from app.models.category import Category
from app.schemas.dashboard import (
    DashboardSummary, CategoryTotal,
    DashboardTrends, MonthlyTotals, CategoryMonthly,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/dashboard", tags=["dashboard"])

# Exclude non-INR transactions that have no INR equivalent
_INR_FILTER = (
    (Transaction.currency == "INR") |
    (Transaction.amount_inr.is_not(None))
)

# The effective amount for aggregation (use amount_inr for non-INR rows)
_eff_amount = case(
    (Transaction.currency == "INR", Transaction.amount),
    else_=Transaction.amount_inr,
)


def _current_period() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _latest_period_with_data(db: Session) -> str:
    """Return the most recent month that has transactions, or current month."""
    result = (
        db.query(func.strftime("%Y-%m", Transaction.date).label("period"))
        .filter(_INR_FILTER)
        .order_by(text("period DESC"))
        .first()
    )
    return result.period if result else _current_period()


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(
    period: Optional[str] = None,
    db: Session = Depends(get_db),
):
    if period is None:
        period = _latest_period_with_data(db)

    period_filter = func.strftime("%Y-%m", Transaction.date) == period

    # Totals
    row = db.query(
        func.sum(case((_eff_amount > 0, _eff_amount), else_=0)).label("income"),
        func.sum(case((_eff_amount < 0, _eff_amount), else_=0)).label("expenses"),
        func.count(Transaction.id).label("cnt"),
    ).filter(period_filter, _INR_FILTER).first()

    income_paise = int(row.income or 0)
    expenses_paise = int(row.expenses or 0)
    net_paise = income_paise + expenses_paise
    savings_rate = (net_paise / income_paise) if income_paise > 0 else None

    # Per-category breakdown
    cat_rows = (
        db.query(
            Category.id,
            Category.slug,
            Category.short_label,
            Category.name,
            Category.type,
            func.sum(_eff_amount).label("total"),
        )
        .join(Transaction, Transaction.category_id == Category.id)
        .filter(period_filter, _INR_FILTER)
        .group_by(Category.id)
        .order_by(func.sum(_eff_amount).asc())
        .all()
    )

    # Uncategorized bucket
    uncat_row = db.query(
        func.sum(_eff_amount).label("total"),
    ).filter(
        period_filter,
        _INR_FILTER,
        Transaction.category_id.is_(None),
    ).scalar()

    by_category = [
        CategoryTotal(
            category_id=r.id,
            category_slug=r.slug,
            category_short_label=r.short_label,
            category_name=r.name,
            category_type=r.type,
            total_paise=int(r.total or 0),
        )
        for r in cat_rows
    ]
    if uncat_row:
        by_category.append(CategoryTotal(
            category_id=None,
            category_slug=None,
            category_short_label="Uncategorized",
            category_name="Uncategorized",
            category_type="expense",
            total_paise=int(uncat_row),
        ))

    return DashboardSummary(
        period=period,
        total_income_paise=income_paise,
        total_expenses_paise=expenses_paise,
        net_paise=net_paise,
        savings_rate=round(savings_rate, 4) if savings_rate is not None else None,
        transaction_count=int(row.cnt or 0),
        by_category=by_category,
    )


@router.get("/people")
def get_people_stats(
    period: Optional[str] = Query(default=None),
    all_time: bool = Query(default=False),
    other_only: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    """
    Group expense transactions by extracted merchant/person name.
    other_only=true restricts to the 'Other' category bucket — use this for dashboard
    enrichment so the subtraction math is guaranteed correct.
    all_time=true ignores period filtering — use this for the Insights People tab.
    Returns top 50 by spend, sorted largest spend first.
    """
    from collections import defaultdict
    from app.utils.upi_parser import extract_name
    from app.models.category import Category

    if not all_time and period is None:
        period = _latest_period_with_data(db)

    query = (
        db.query(Transaction.description, _eff_amount)
        .filter(_INR_FILTER, _eff_amount < 0)
    )

    if other_only:
        other_cat = db.query(Category.id).filter(Category.short_label == "Other").scalar()
        if other_cat:
            query = query.filter(Transaction.category_id == other_cat)

    if not all_time and period:
        query = query.filter(func.strftime("%Y-%m", Transaction.date) == period)

    rows = query.all()

    groups: dict[str, dict] = defaultdict(lambda: {
        "name": "",
        "count": 0,
        "total_paise": 0,
        "is_known_merchant": False,
        "category": None,
    })

    for desc, amount in rows:
        name, category = extract_name(desc or "")
        key = name.lower()
        groups[key]["name"] = name
        groups[key]["count"] += 1
        groups[key]["total_paise"] += int(amount or 0)
        if category and not groups[key]["is_known_merchant"]:
            groups[key]["is_known_merchant"] = True
            groups[key]["category"] = category

    result = [
        {
            "name": v["name"],
            "count": v["count"],
            "total_paise": v["total_paise"],
            "is_known_merchant": v["is_known_merchant"],
            "category": v["category"],
            "is_recurring": v["count"] >= 2,
        }
        for v in groups.values()
        if v["name"]
    ]
    result.sort(key=lambda x: x["total_paise"])

    return {"period": period or "all", "people": result[:50]}


@router.get("/trends", response_model=DashboardTrends)
def dashboard_trends(
    months: int = Query(default=6, ge=1, le=24),
    db: Session = Depends(get_db),
):
    # Monthly income/expense/net
    monthly_rows = (
        db.query(
            func.strftime("%Y-%m", Transaction.date).label("period"),
            func.sum(case((_eff_amount > 0, _eff_amount), else_=0)).label("income"),
            func.sum(case((_eff_amount < 0, _eff_amount), else_=0)).label("expenses"),
        )
        .filter(_INR_FILTER)
        .group_by(text("period"))
        .order_by(text("period DESC"))
        .limit(months)
        .all()
    )

    monthly_list = []
    for r in reversed(monthly_rows):
        inc = int(r.income or 0)
        exp = int(r.expenses or 0)
        net = inc + exp
        monthly_list.append(MonthlyTotals(
            period=r.period,
            income_paise=inc,
            expenses_paise=exp,
            net_paise=net,
            savings_rate=round(net / inc, 4) if inc > 0 else None,
        ))

    # Get periods we're returning
    periods = [m.period for m in monthly_list]

    # Per-category breakdown by month
    if periods:
        cat_monthly = (
            db.query(
                func.strftime("%Y-%m", Transaction.date).label("period"),
                Category.slug,
                Category.short_label,
                Category.type,
                func.sum(_eff_amount).label("total"),
            )
            .join(Category, Transaction.category_id == Category.id)
            .filter(
                _INR_FILTER,
                func.strftime("%Y-%m", Transaction.date).in_(periods),
            )
            .group_by(text("period"), Category.id)
            .order_by(Category.slug, text("period"))
            .all()
        )

        # Group into per-category structure
        from collections import defaultdict
        cat_data: dict[str, dict] = {}
        for r in cat_monthly:
            if r.slug not in cat_data:
                cat_data[r.slug] = {
                    "category_slug": r.slug,
                    "category_short_label": r.short_label,
                    "category_type": r.type,
                    "monthly": {},
                }
            cat_data[r.slug]["monthly"][r.period] = int(r.total or 0)

        by_category = [
            CategoryMonthly(
                category_slug=v["category_slug"],
                category_short_label=v["category_short_label"],
                category_type=v["category_type"],
                monthly=[
                    {"period": p, "total_paise": v["monthly"].get(p, 0)}
                    for p in periods
                ],
            )
            for v in cat_data.values()
        ]
    else:
        by_category = []

    return DashboardTrends(months=monthly_list, by_category=by_category)
