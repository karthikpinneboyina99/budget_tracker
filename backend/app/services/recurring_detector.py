"""Heuristic recurring-transaction detection with optional LLM label cleanup."""
import json
import logging
import re
from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from app.models.recurring import RecurringGroup
from app.models.transaction import Transaction
from app.prompts import RECURRING_LABEL_PROMPT
from app.services.openrouter_client import call_llm_for_json
from app.utils.json_repair import repair_and_parse

logger = logging.getLogger(__name__)

RECURRING_FUZZY_THRESHOLD = 85

_UPI_NOISE = re.compile(
    r"(UPI[-/]?|NEFT[-/]?|IMPS[-/]?|POS |ACH |NACH |SI |ECS |\d{6,}|"
    r"@[a-z0-9]+|[-_/]{2,})",
    re.IGNORECASE,
)
_SPACES = re.compile(r"\s{2,}")


def _normalize(desc: str) -> str:
    s = _UPI_NOISE.sub(" ", desc)
    s = _SPACES.sub(" ", s).strip().lower()
    return s


def _infer_frequency(intervals_days: list[float]) -> str:
    if not intervals_days:
        return "irregular"
    med = median(intervals_days)
    if med <= 10:
        return "weekly"
    if med <= 45:
        return "monthly"
    if med <= 400:
        return "yearly"
    return "irregular"


def _fuzzy_merge(groups: dict[str, list[int]]) -> list[list[int]]:
    """Union-find fuzzy merge of normalized names into clusters of tx ids."""
    names = list(groups.keys())
    parent = list(range(len(names)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int):
        parent[find(a)] = find(b)

    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            score = fuzz.token_sort_ratio(names[i], names[j])
            if score >= RECURRING_FUZZY_THRESHOLD:
                union(i, j)

    clusters: dict[int, list[int]] = defaultdict(list)
    for i, name in enumerate(names):
        clusters[find(i)].extend(groups[name])
    return list(clusters.values())


def _build_candidate_groups(db: Session) -> list[dict]:
    """Return raw candidate groups (before LLM) from all expense transactions."""
    txs = (
        db.query(Transaction)
        .filter(Transaction.amount < 0)
        .order_by(Transaction.date)
        .all()
    )
    by_norm: dict[str, list[Transaction]] = defaultdict(list)
    for tx in txs:
        key = _normalize(tx.description)
        if key:
            by_norm[key].append(tx)

    # Build tx_id clusters via fuzzy merge
    name_to_ids: dict[str, list[int]] = {k: [t.id for t in v] for k, v in by_norm.items()}
    id_clusters = _fuzzy_merge(name_to_ids)

    # Build id→tx lookup
    tx_map: dict[int, Transaction] = {tx.id: tx for tx in txs}

    candidates = []
    for cluster_ids in id_clusters:
        cluster_txs = [tx_map[i] for i in cluster_ids if i in tx_map]
        if len(cluster_txs) < 2:
            continue
        cluster_txs.sort(key=lambda t: t.date)
        first = cluster_txs[0].date
        last = cluster_txs[-1].date
        span = (last - first).days
        if span < 14:
            continue

        dates = [t.date for t in cluster_txs]
        intervals = [(dates[i + 1] - dates[i]).days for i in range(len(dates) - 1)]
        frequency = _infer_frequency([float(x) for x in intervals])

        amounts = [abs(t.amount) for t in cluster_txs]
        avg_amount = int(sum(amounts) / len(amounts))

        # Representative name: pick the description that appears most
        from collections import Counter
        rep_name = Counter(t.description for t in cluster_txs).most_common(1)[0][0]

        candidates.append({
            "_tx_ids": cluster_ids,
            "merchant_normalized_name": _normalize(rep_name),
            "raw_name": rep_name,
            "frequency": frequency,
            "average_amount": avg_amount,
            "first_seen_date": first,
            "last_seen_date": last,
            "count": len(cluster_txs),
        })

    return candidates


class _LabelItem:
    def __init__(self, d: dict):
        self.group_id: int = d.get("group_id", -1)
        self.is_recurring: bool = bool(d.get("is_recurring", True))
        self.label: str | None = d.get("label") or None
        self.frequency: str = d.get("frequency", "irregular")


def _label_via_llm(candidates: list[dict]) -> dict[int, _LabelItem]:
    """Send candidate groups to LLM for label + is_recurring confirmation. Returns by temp id."""
    groups_for_llm = [
        {
            "group_id": i,
            "merchant": c["raw_name"],
            "count": c["count"],
            "average_amount_inr": round(c["average_amount"] / 100, 2),
            "frequency": c["frequency"],
        }
        for i, c in enumerate(candidates)
    ]
    try:
        raw = call_llm_for_json(
            RECURRING_LABEL_PROMPT.format(groups_json=json.dumps(groups_for_llm, ensure_ascii=False))
        )
        items_raw = repair_and_parse(raw) if isinstance(raw, str) else raw
    except Exception as exc:
        logger.warning(f"LLM labeling failed, using heuristics only: {exc}")
        return {}

    result: dict[int, _LabelItem] = {}
    for item in items_raw:
        try:
            li = _LabelItem(item)
            result[li.group_id] = li
        except Exception:
            continue
    return result


def detect_and_save(db: Session, use_llm: bool = False) -> int:
    """Run full recurring detection pipeline. Returns number of groups created/updated."""
    candidates = _build_candidate_groups(db)
    if not candidates:
        return 0

    label_map: dict[int, _LabelItem] = {}

    saved = 0
    for i, cand in enumerate(candidates):
        llm = label_map.get(i)

        # Skip if LLM explicitly says not recurring
        if llm and not llm.is_recurring:
            continue

        label = (llm.label if llm else None) or cand["raw_name"]
        frequency = (llm.frequency if llm else None) or cand["frequency"]
        norm_name = cand["merchant_normalized_name"]

        # Upsert group by normalized name
        group = (
            db.query(RecurringGroup)
            .filter(RecurringGroup.merchant_normalized_name == norm_name)
            .first()
        )
        if group:
            group.label = label
            group.average_amount = cand["average_amount"]
            group.frequency = frequency
            group.last_seen_date = cand["last_seen_date"]
        else:
            group = RecurringGroup(
                merchant_normalized_name=norm_name,
                label=label,
                average_amount=cand["average_amount"],
                frequency=frequency,
                first_seen_date=cand["first_seen_date"],
                last_seen_date=cand["last_seen_date"],
                status="active",
            )
            db.add(group)
            db.flush()

        # Mark transactions
        for tx_id in cand["_tx_ids"]:
            tx = db.get(Transaction, tx_id)
            if tx:
                tx.is_recurring = True
                tx.recurring_group_id = group.id

        saved += 1

    db.commit()
    return saved
