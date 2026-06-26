from collections import defaultdict
from datetime import date, timedelta
from sqlalchemy.orm import Session
from app.models.transaction import Transaction, MoodTag
from app.models.category import Category
from app.models.settings_model import AppSettings


def _get_settings(db: Session) -> AppSettings:
    s = db.query(AppSettings).filter(AppSettings.id == 1).first()
    if not s:
        s = AppSettings(id=1)
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


def _eff_spend(tx: Transaction) -> int:
    return abs(tx.amount if tx.currency == "INR" else (tx.amount_inr or 0))


def get_no_spend_streak(db: Session) -> dict:
    settings = _get_settings(db)
    disc_ids: list[int] = settings.discretionary_category_ids or []

    if not disc_ids:
        # Fallback: use common discretionary categories
        cats = db.query(Category).filter(
            Category.slug.in_(["dining_restaurants", "entertainment_leisure", "shopping_retail", "online_food_delivery"])
        ).all()
        disc_ids = [c.id for c in cats]

    # Get all dates with discretionary expense transactions
    spend_dates: set[str] = set()
    txs = (
        db.query(Transaction)
        .filter(
            Transaction.category_id.in_(disc_ids) if disc_ids else True,
            Transaction.amount < 0,
        )
        .all()
    )
    for tx in txs:
        spend_dates.add(tx.date.isoformat())

    if not txs:
        return {
            "current_streak": 0,
            "longest_streak": 0,
            "calendar": [],
            "message": "No transactions yet.",
        }

    # Build calendar from first tx date to today
    all_dates = sorted({tx.date for tx in txs})
    if not all_dates:
        return {"current_streak": 0, "longest_streak": 0, "calendar": [], "message": "No transactions yet."}

    start = all_dates[0]
    today = date.today()
    calendar = []
    d = start
    while d <= today:
        calendar.append({"date": d.isoformat(), "no_spend": d.isoformat() not in spend_dates})
        d += timedelta(days=1)

    # Current streak: count back from today
    current_streak = 0
    d = today
    while d >= start:
        if d.isoformat() not in spend_dates:
            current_streak += 1
        else:
            break
        d -= timedelta(days=1)

    # Longest streak
    longest = cur = 0
    for entry in calendar:
        if entry["no_spend"]:
            cur += 1
            longest = max(longest, cur)
        else:
            cur = 0

    return {
        "current_streak": current_streak,
        "longest_streak": longest,
        "calendar": calendar,
    }


def get_roundup_savings(db: Session, unit: int | None = None) -> dict:
    settings = _get_settings(db)
    roundup_unit = unit or settings.roundup_unit  # rupees

    txs = (
        db.query(Transaction)
        .filter(
            Transaction.amount < 0,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )

    monthly: dict[str, int] = defaultdict(int)
    total = 0
    unit_paise = roundup_unit * 100

    if unit_paise <= 0:
        return {
            "total_hypothetical_paise": 0,
            "roundup_unit_rupees": roundup_unit,
            "monthly": [],
            "disclaimer": "Set a round-up unit in Settings to enable this feature.",
        }

    for tx in txs:
        spend = _eff_spend(tx)
        remainder = spend % unit_paise
        roundup = (unit_paise - remainder) if remainder != 0 else 0
        total += roundup
        monthly[tx.date.strftime("%Y-%m")] += roundup

    return {
        "total_hypothetical_paise": total,
        "roundup_unit_rupees": roundup_unit,
        "monthly": [
            {"period": k, "roundup_paise": v}
            for k, v in sorted(monthly.items())
        ],
        "disclaimer": "Hypothetical savings — no real transfers occur.",
    }


def get_mood_spend(db: Session) -> dict:
    txs = (
        db.query(Transaction)
        .filter(
            Transaction.mood_tag.is_not(None),
            Transaction.amount < 0,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )

    buckets: dict[str, dict] = defaultdict(lambda: {"count": 0, "total_paise": 0})
    for tx in txs:
        tag = tx.mood_tag.value if tx.mood_tag else "unknown"
        spend = _eff_spend(tx)
        buckets[tag]["count"] += 1
        buckets[tag]["total_paise"] += spend

    result = []
    for tag in [m.value for m in MoodTag]:
        b = buckets[tag]
        avg = b["total_paise"] // b["count"] if b["count"] else 0
        result.append({
            "mood": tag,
            "count": b["count"],
            "total_paise": b["total_paise"],
            "average_paise": avg,
        })
    return {"by_mood": result}


def get_cost_per_meal(db: Session) -> dict:
    settings = _get_settings(db)
    home_cost = settings.home_meal_cost_estimate  # paise per meal

    food_cat = db.query(Category).filter(Category.slug == "online_food_delivery").first()
    if not food_cat:
        return {
            "avg_delivery_order_paise": 0,
            "home_meal_cost_paise": home_cost,
            "order_count": 0,
            "savings_scenarios": [],
        }

    txs = (
        db.query(Transaction)
        .filter(
            Transaction.category_id == food_cat.id,
            Transaction.amount < 0,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )

    total_spend = sum(_eff_spend(tx) for tx in txs)
    order_count = len(txs)
    avg_order = total_spend // order_count if order_count else 0

    scenarios = []
    for cook_n in [2, 5, 10]:
        savings = (avg_order - home_cost) * cook_n
        if savings > 0:
            scenarios.append({
                "cook_instead_n": cook_n,
                "savings_paise": savings,
            })

    return {
        "avg_delivery_order_paise": avg_order,
        "home_meal_cost_paise": home_cost,
        "order_count": order_count,
        "total_spend_paise": total_spend,
        "savings_scenarios": scenarios,
    }
