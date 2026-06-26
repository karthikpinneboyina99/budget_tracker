from collections import defaultdict
from sqlalchemy.orm import Session
from rapidfuzz import fuzz
from app.models.transaction import Transaction
from app.models.category import Category
from app.utils.upi_parser import extract_name as _upi_extract

RESTAURANT_FUZZY_THRESHOLD = 90


def _get_name(tx: Transaction) -> str:
    if tx.merchant_detail and tx.merchant_detail.strip():
        return tx.merchant_detail.strip()
    raw = (tx.description or "").strip()
    name, _ = _upi_extract(raw)
    return name


def _eff_spend(tx: Transaction) -> int:
    return abs(tx.amount if tx.currency == "INR" else (tx.amount_inr or 0))


def _fuzzy_merge(names: list[str]) -> dict[str, str]:
    """Union-find with rapidfuzz token_sort_ratio to merge near-duplicate names."""
    canonical: dict[str, str] = {n: n for n in names}

    def root(n: str) -> str:
        while canonical[n] != n:
            canonical[n] = canonical[canonical[n]]
            n = canonical[n]
        return n

    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if fuzz.token_sort_ratio(a.lower(), b.lower()) >= RESTAURANT_FUZZY_THRESHOLD:
                ra, rb = root(a), root(b)
                if ra != rb:
                    winner = ra if len(ra) <= len(rb) else rb
                    loser = rb if winner == ra else ra
                    canonical[loser] = winner

    return {n: root(n) for n in names}


def get_restaurant_stats(db: Session) -> dict:
    food_cat = db.query(Category).filter(Category.slug == "online_food_delivery").first()
    dining_cat = db.query(Category).filter(Category.slug == "dining_restaurants").first()

    cat_ids = [c.id for c in [food_cat, dining_cat] if c]
    if not cat_ids:
        return {"restaurants": [], "total_orders": 0, "total_spend_paise": 0}

    txs = (
        db.query(Transaction)
        .filter(
            Transaction.category_id.in_(cat_ids),
            Transaction.amount < 0,
            (Transaction.currency == "INR") | (Transaction.amount_inr.is_not(None)),
        )
        .all()
    )
    if not txs:
        return {"restaurants": [], "total_orders": 0, "total_spend_paise": 0}

    raw_names = list({_get_name(tx) for tx in txs})
    canon_map = _fuzzy_merge(raw_names)

    stats: dict[str, dict] = defaultdict(lambda: {
        "order_count": 0,
        "total_spend_paise": 0,
        "monthly": defaultdict(int),
    })

    for tx in txs:
        canon = canon_map.get(_get_name(tx), _get_name(tx))
        spend = _eff_spend(tx)
        stats[canon]["order_count"] += 1
        stats[canon]["total_spend_paise"] += spend
        stats[canon]["monthly"][tx.date.strftime("%Y-%m")] += spend

    restaurants = [
        {
            "name": name,
            "order_count": s["order_count"],
            "total_spend_paise": s["total_spend_paise"],
            "average_order_paise": s["total_spend_paise"] // s["order_count"],
            "monthly_spend": [
                {"period": k, "spend_paise": v}
                for k, v in sorted(s["monthly"].items())
            ],
        }
        for name, s in stats.items()
    ]
    restaurants.sort(key=lambda r: r["order_count"], reverse=True)

    return {
        "restaurants": restaurants,
        "total_orders": sum(r["order_count"] for r in restaurants),
        "total_spend_paise": sum(r["total_spend_paise"] for r in restaurants),
    }
