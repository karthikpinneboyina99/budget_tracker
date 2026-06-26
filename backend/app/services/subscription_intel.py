from collections import defaultdict
from sqlalchemy.orm import Session
from rapidfuzz import fuzz

from app.models.recurring import RecurringGroup
from app.models.transaction import Transaction
from app.services.recurring_detector import RECURRING_FUZZY_THRESHOLD

PRICE_DRIFT_THRESHOLD = 0.07  # 7% increase triggers drift flag

# Static lookup of common Indian-market subscription clusters
SUBSCRIPTION_CLUSTERS: dict[str, list[str]] = {
    "OTT / Streaming": [
        "Netflix", "Amazon Prime", "Prime Video", "Disney+", "Hotstar",
        "SonyLIV", "Zee5", "JioCinema", "MX Player", "Apple TV", "HBO Max",
    ],
    "Food Delivery Loyalty": [
        "Swiggy One", "Swiggy Super", "Zomato Gold", "Zomato Pro",
    ],
    "Music Streaming": [
        "Spotify", "Apple Music", "JioSaavn", "Gaana", "YouTube Music",
        "Amazon Music", "Wynk",
    ],
    "Cloud Storage": [
        "Google One", "iCloud", "Dropbox", "OneDrive", "Box",
    ],
    "Gym / Fitness": [
        "Cult.fit", "Fitpass", "Gold's Gym", "Anytime Fitness", "Healthify",
    ],
    "News / Magazines": [
        "The Hindu", "Economic Times", "Times of India", "Mint",
        "Business Standard", "Scroll", "The Wire",
    ],
}


def _match_cluster(label: str) -> str | None:
    for cluster, keywords in SUBSCRIPTION_CLUSTERS.items():
        for kw in keywords:
            if fuzz.partial_ratio(label.lower(), kw.lower()) >= RECURRING_FUZZY_THRESHOLD:
                return cluster
    return None


def get_overlaps(db: Session) -> list[dict]:
    """Find active subscriptions that land in the same cluster (potential overlaps)."""
    active = db.query(RecurringGroup).filter(RecurringGroup.status == "active").all()

    cluster_groups: dict[str, list[RecurringGroup]] = defaultdict(list)
    for g in active:
        label = g.label or g.merchant_normalized_name
        cluster = _match_cluster(label)
        if cluster:
            cluster_groups[cluster].append(g)

    overlaps = []
    for cluster, groups in cluster_groups.items():
        if len(groups) >= 2:
            combined = sum(
                g.average_amount * (52 if g.frequency == "weekly" else 1 if g.frequency == "yearly" else 12)
                // (52 if g.frequency == "weekly" else 12 if g.frequency == "monthly" else 1)
                for g in groups
            )
            overlaps.append({
                "cluster": cluster,
                "group_count": len(groups),
                "groups": [
                    {
                        "id": g.id,
                        "label": g.label or g.merchant_normalized_name,
                        "average_amount_paise": g.average_amount,
                        "frequency": g.frequency,
                    }
                    for g in groups
                ],
                "combined_monthly_paise": combined,
            })

    return overlaps


def get_price_history(db: Session, group_id: int) -> dict:
    """Compare first 2 vs last 2 transaction amounts to detect price drift."""
    group = db.query(RecurringGroup).filter(RecurringGroup.id == group_id).first()
    if not group:
        return {"error": "Group not found"}

    txs = (
        db.query(Transaction)
        .filter(Transaction.recurring_group_id == group_id)
        .order_by(Transaction.date.asc())
        .all()
    )

    series = [
        {"date": tx.date.isoformat(), "amount_paise": abs(tx.amount)}
        for tx in txs
        if tx.amount < 0
    ]

    if len(series) < 2:
        return {
            "series": series,
            "drift_pct": 0.0,
            "price_drift_detected": False,
            "message": "Not enough data to detect price drift.",
        }

    first_two_avg = sum(s["amount_paise"] for s in series[:2]) / 2
    last_two_avg = sum(s["amount_paise"] for s in series[-2:]) / 2

    if first_two_avg == 0:
        drift_pct = 0.0
    else:
        drift_pct = (last_two_avg - first_two_avg) / first_two_avg

    drift_detected = drift_pct > PRICE_DRIFT_THRESHOLD

    return {
        "series": series,
        "drift_pct": round(drift_pct * 100, 1),
        "price_drift_detected": drift_detected,
        "first_avg_paise": int(first_two_avg),
        "latest_avg_paise": int(last_two_avg),
        "message": (
            f"Price increased by {drift_pct*100:.1f}% since you started."
            if drift_detected else "No significant price drift detected."
        ),
    }
