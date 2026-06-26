from collections import defaultdict
from sqlalchemy.orm import Session
from rapidfuzz import fuzz

from app.models.transaction import Transaction
from app.models.merchant import MerchantIdentity

IDENTITY_FUZZY_THRESHOLD = 80  # more conservative — wrong merge mixes different people's finances


def _normalize(s: str) -> str:
    import re
    s = re.sub(r"\b(upi|neft|imps|pos|rrn|ref|cr|dr)\b", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\d{6,}", "", s)
    s = re.sub(r"@\S+", "", s)
    return s.strip().lower()


def get_suggestions(db: Session, limit: int = 20) -> list[dict]:
    """
    Find groups of transaction descriptions that look like the same merchant
    but are stored differently. Returns candidate groups for user review.
    Manual-confirm only — never auto-merge.
    """
    txs = (
        db.query(Transaction)
        .filter(Transaction.merchant_identity_id.is_(None))
        .all()
    )

    # Collect unique normalized descriptions → list of raw descriptions
    norm_to_raws: dict[str, set[str]] = defaultdict(set)
    for tx in txs:
        raw = tx.merchant_detail or tx.description
        norm_to_raws[_normalize(raw)].add(raw)

    unique_norms = list(norm_to_raws.keys())

    # Union-find to cluster similar normalized descriptions
    parent = {n: n for n in unique_norms}

    def root(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, a in enumerate(unique_norms):
        for b in unique_norms[i + 1:]:
            if fuzz.token_sort_ratio(a, b) >= IDENTITY_FUZZY_THRESHOLD:
                ra, rb = root(a), root(b)
                if ra != rb:
                    parent[rb] = ra

    # Collect clusters with ≥2 distinct raw descriptions
    clusters: dict[str, set[str]] = defaultdict(set)
    for norm in unique_norms:
        r = root(norm)
        clusters[r].update(norm_to_raws[norm])

    suggestions = []
    for canonical_norm, raw_set in clusters.items():
        if len(raw_set) >= 2:
            raws = sorted(raw_set)
            suggestions.append({
                "suggested_canonical": max(raws, key=len),  # longest name as canonical
                "variants": raws,
                "transaction_count": sum(
                    1 for tx in txs
                    if (tx.merchant_detail or tx.description) in raw_set
                ),
            })

    suggestions.sort(key=lambda x: x["transaction_count"], reverse=True)
    return suggestions[:limit]


def merge_identities(db: Session, canonical_name: str, variants: list[str]) -> MerchantIdentity:
    """
    Create or retrieve a MerchantIdentity for canonical_name and link all
    matching transactions. This is the confirmed-merge action.
    """
    identity = (
        db.query(MerchantIdentity)
        .filter(MerchantIdentity.canonical_name == canonical_name)
        .first()
    )
    if not identity:
        identity = MerchantIdentity(
            canonical_name=canonical_name,
            alias_descriptions=variants,
        )
        db.add(identity)
        db.flush()

    # Retroactively link transactions
    for tx in db.query(Transaction).all():
        raw = tx.merchant_detail or tx.description
        if raw in variants or raw == canonical_name:
            tx.merchant_identity_id = identity.id

    db.commit()
    db.refresh(identity)
    return identity
