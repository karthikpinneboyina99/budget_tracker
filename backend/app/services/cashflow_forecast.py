from collections import defaultdict
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.models.transaction import Transaction
from app.models.settings_model import AppSettings


def _get_settings(db: Session) -> AppSettings:
    s = db.query(AppSettings).filter(AppSettings.id == 1).first()
    if not s:
        s = AppSettings(id=1)
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


def get_cashflow_forecast(db: Session, days: int = 30) -> dict:
    """
    Project daily balance for the next `days` days.
    Starting point: most recent transaction with balance_after; falls back to
    estimated balance from the last 3 months of net flow.
    """
    settings = _get_settings(db)

    # Find last known balance
    last_tx_with_balance = (
        db.query(Transaction)
        .filter(
            Transaction.balance_after.is_not(None),
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .order_by(Transaction.date.desc())
        .first()
    )

    if last_tx_with_balance:
        starting_balance = last_tx_with_balance.balance_after
        balance_as_of = last_tx_with_balance.date
    elif settings.current_balance_override:
        starting_balance = settings.current_balance_override
        balance_as_of = settings.current_balance_as_of or date.today()
    else:
        starting_balance = None
        balance_as_of = date.today()

    # Compute daily average income and expense from last 90 days
    cutoff = date.today() - timedelta(days=90)
    recent_txs = (
        db.query(Transaction)
        .filter(
            Transaction.date >= cutoff,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )

    daily_totals: dict[str, int] = defaultdict(int)
    for tx in recent_txs:
        eff = tx.amount if tx.currency == "INR" else (tx.amount_inr or 0)
        daily_totals[tx.date.isoformat()] += eff

    n_days = len(daily_totals) or 1
    total_net = sum(daily_totals.values())
    avg_daily_net = total_net / n_days

    # Build projection
    today = date.today()
    if starting_balance is None:
        # No balance data — can't project, return empty with message
        return {
            "has_balance_data": False,
            "projection": [],
            "tight_date": None,
            "critical_date": None,
            "message": (
                "No starting balance available. Upload a bank statement that includes "
                "running balance, or set your current balance in Settings."
            ),
        }

    projection = []
    balance = starting_balance
    tight_date: str | None = None
    critical_date: str | None = None

    for i in range(days):
        d = today + timedelta(days=i)
        balance += avg_daily_net  # apply average daily net
        entry = {
            "date": d.isoformat(),
            "projected_balance_paise": int(balance),
        }
        projection.append(entry)

        if tight_date is None and balance < settings.safety_buffer_amount:
            tight_date = d.isoformat()
        if critical_date is None and balance < 0:
            critical_date = d.isoformat()

    return {
        "has_balance_data": True,
        "starting_balance_paise": starting_balance,
        "balance_as_of": balance_as_of.isoformat() if balance_as_of else None,
        "avg_daily_net_paise": int(avg_daily_net),
        "projection": projection,
        "tight_date": tight_date,
        "critical_date": critical_date,
        "safety_buffer_paise": settings.safety_buffer_amount,
    }
