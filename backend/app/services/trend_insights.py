from collections import defaultdict
from datetime import date, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import case as sql_case
from app.models.transaction import Transaction
from app.models.category import Category

# Named constants per spec
SEASONAL_SPIKE_THRESHOLD = 0.50  # 50% above trailing-12-month average

# Festival windows not in public-holiday calendar (month, day_start, day_end)
SUPPLEMENTAL_FESTIVAL_WINDOWS: list[dict] = [
    {"label": "Wedding Season", "month_start": 11, "month_end": 2},   # Nov–Feb
    {"label": "Christmas & New Year", "month_start": 12, "month_end": 1},
]

_eff_amount = lambda tx: tx.amount if tx.currency == "INR" else (tx.amount_inr or 0)


def _slope(xs: list[float], ys: list[float]) -> float:
    """Plain-Python least-squares slope (no numpy needed per spec)."""
    n = len(xs)
    if n < 2:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    var_x = sum((x - mx) ** 2 for x in xs)
    return cov / var_x if var_x else 0.0


def _monthly_totals(db: Session, n_months: int = 12) -> list[dict]:
    """Returns list of {period, income_paise, expenses_paise} for last n_months."""
    txs = (
        db.query(Transaction)
        .filter(
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None))
        )
        .all()
    )
    buckets: dict[str, dict] = defaultdict(lambda: {"income": 0, "expenses": 0})
    for tx in txs:
        period = tx.date.strftime("%Y-%m")
        eff = _eff_amount(tx)
        if eff > 0:
            buckets[period]["income"] += eff
        else:
            buckets[period]["expenses"] += abs(eff)

    periods = sorted(buckets.keys())[-n_months:]
    return [
        {
            "period": p,
            "income_paise": buckets[p]["income"],
            "expenses_paise": buckets[p]["expenses"],
        }
        for p in periods
    ]


def get_lifestyle_creep(db: Session, n_months: int = 6) -> dict:
    monthly = _monthly_totals(db, n_months)
    if len(monthly) < 2:
        return {
            "months": monthly,
            "expense_slope": 0.0,
            "income_slope": 0.0,
            "monthly_expense_growth_rate": 0.0,
            "creep_detected": False,
            "message": "Not enough data to detect lifestyle creep.",
        }

    xs = list(range(len(monthly)))
    expense_slope = _slope(xs, [m["expenses_paise"] for m in monthly])
    income_slope = _slope(xs, [m["income_paise"] for m in monthly])

    # Creep: expenses growing faster than income (or income flat/falling)
    avg_expense = sum(m["expenses_paise"] for m in monthly) / len(monthly)
    monthly_growth_rate = expense_slope / avg_expense if avg_expense else 0.0
    creep_detected = expense_slope > 0 and (income_slope <= 0 or expense_slope > income_slope * 1.5)

    return {
        "months": monthly,
        "expense_slope": round(expense_slope, 2),
        "income_slope": round(income_slope, 2),
        "monthly_expense_growth_rate": round(monthly_growth_rate, 4),
        "creep_detected": creep_detected,
        "message": (
            "Your monthly expenses are rising faster than income — possible lifestyle creep."
            if creep_detected else "Spending growth looks healthy relative to income."
        ),
    }


def _get_festival_label(year: int, month: int) -> str | None:
    """Check if year-month falls within a festival window."""
    try:
        import holidays as hol_lib
        india = hol_lib.India(years=year)
        for h_date, h_name in india.items():
            window_start = h_date - timedelta(days=14)
            window_end = h_date + timedelta(days=14)
            period_start = date(year, month, 1)
            period_end = date(year, month, 28)
            if not (period_end < window_start or period_start > window_end):
                return h_name
    except Exception:
        pass

    # Supplemental windows
    for win in SUPPLEMENTAL_FESTIVAL_WINDOWS:
        ms, me = win["month_start"], win["month_end"]
        if ms <= me:
            if ms <= month <= me:
                return win["label"]
        else:
            if month >= ms or month <= me:
                return win["label"]
    return None


def get_seasonal_spikes(db: Session) -> dict:
    monthly = _monthly_totals(db, 24)
    if len(monthly) < 3:
        return {"spikes": [], "message": "Need at least 3 months of data."}

    # Trailing-12 month average expenses
    trailing = monthly[-12:]
    avg_expense = sum(m["expenses_paise"] for m in trailing) / len(trailing) if trailing else 0

    spikes = []
    for m in monthly:
        if avg_expense > 0 and m["expenses_paise"] > avg_expense * (1 + SEASONAL_SPIKE_THRESHOLD):
            year, month_num = int(m["period"][:4]), int(m["period"][5:])
            label = _get_festival_label(year, month_num) or f"Seasonal spending spike — {m['period']}"
            spikes.append({
                "period": m["period"],
                "expenses_paise": m["expenses_paise"],
                "avg_baseline_paise": int(avg_expense),
                "spike_pct": round((m["expenses_paise"] / avg_expense - 1) * 100, 1),
                "label": label,
            })

    return {"spikes": spikes, "trailing_avg_paise": int(avg_expense)}


def get_daily_heatmap(db: Session) -> dict:
    """Daily total expense for calendar heatmap."""
    txs = (
        db.query(Transaction)
        .filter(
            Transaction.amount < 0,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )
    buckets: dict[str, int] = defaultdict(int)
    for tx in txs:
        buckets[tx.date.isoformat()] += abs(_eff_amount(tx))

    return {
        "days": [{"date": d, "total_paise": v} for d, v in sorted(buckets.items())]
    }


def get_timing_heatmap(db: Session) -> dict:
    """Spend bucketed by day-of-week and hour-of-day."""
    txs = (
        db.query(Transaction)
        .filter(
            Transaction.amount < 0,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )

    DOW_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    dow: dict[int, int] = defaultdict(int)
    hour: dict[int, int] = defaultdict(int)
    hour_count = 0

    for tx in txs:
        spend = abs(_eff_amount(tx))
        dow[tx.date.weekday()] += spend
        if tx.transaction_time and len(tx.transaction_time) >= 2:
            try:
                h = int(tx.transaction_time[:2])
                hour[h] += spend
                hour_count += 1
            except ValueError:
                pass

    return {
        "by_day_of_week": [
            {"day": DOW_LABELS[i], "total_paise": dow.get(i, 0)}
            for i in range(7)
        ],
        "by_hour": [
            {"hour": h, "total_paise": hour.get(h, 0)}
            for h in range(24)
        ] if hour_count >= 15 else [],
        "has_hour_data": hour_count >= 15,
    }


def get_category_histogram(db: Session) -> dict:
    """Transaction amount distribution (expense) per category."""
    txs = (
        db.query(Transaction, Category)
        .join(Category, Transaction.category_id == Category.id, isouter=True)
        .filter(
            Transaction.amount < 0,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )
    BUCKETS = [
        (0, 10000, "₹0–100"),
        (10000, 50000, "₹100–500"),
        (50000, 100000, "₹500–1k"),
        (100000, 500000, "₹1k–5k"),
        (500000, 1000000, "₹5k–10k"),
        (1000000, None, "₹10k+"),
    ]
    overall: dict[str, int] = defaultdict(int)
    for lo, hi, label in BUCKETS:
        overall[label] = 0

    for tx, cat in txs:
        spend = abs(tx.amount if tx.currency == "INR" else (tx.amount_inr or 0))
        for lo, hi, label in BUCKETS:
            if spend >= lo and (hi is None or spend < hi):
                overall[label] += 1
                break

    return {
        "buckets": [
            {"label": label, "count": overall[label]}
            for _, _, label in BUCKETS
        ]
    }
