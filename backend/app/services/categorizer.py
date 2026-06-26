"""
Keyword-based transaction categorizer — no LLM, instant, works offline.
Matches description text against Indian merchant/keyword lists per category.
"""
import logging
import re
from sqlalchemy.orm import Session

from app.models.transaction import Transaction
from app.models.category import Category

logger = logging.getLogger(__name__)

# ── Keyword rules (order = priority; first match wins) ───────────────────────
# Keys are Category.name values from CATEGORY_SEEDS.

_RULES: list[tuple[str, list[str]]] = [
    ("Income", [
        "salary", "payroll", "stipend", "dividend", "interest credited",
        "neft cr", "imps cr", "credit interest", "interest earned",
        "refund", "cashback", "reward", "reversal",
    ]),
    ("Rent/Mortgage & Housing", [
        "rent", "housing", "maintenance", "society", "flat",
        "apartment", "houseowner", "landlord",
    ]),
    ("Online Food Delivery (Swiggy, Zomato, etc.)", [
        "swiggy", "zomato", "blinkit", "zepto", "dunzo", "grofers",
        "bigbasket", "jiomart", "eatsure", "faasos", "box8",
        "oven story", "mojo pizza", "lunchbox",
    ]),
    ("Groceries", [
        "grocery", "groceries", "supermarket", "dmart", "reliance fresh",
        "nature's basket", "more supermarket", "star bazaar", "spencers",
        "metro cash", "wholesale", "sabzi", "vegetable", "kirana",
    ]),
    ("Dining & Restaurants", [
        "restaurant", "cafe", "coffee", "pizza", "burger", "hotel",
        "dhaba", "bar ", " pub", "lounge", "bistro", "grill",
        "eatery", "bakery", "halwai", "chai", "juice", "food court",
        "mcdonald", "kfc", "subway", "dominos", "pizza hut", "burger king",
        "starbucks", "ccd ", "barista", "chaayos",
    ]),
    ("Transportation & Gas", [
        "ola ", "uber", "rapido", "meru", "ixigo", "redbus",
        "metro card", "metro rail", "dmrc", "bmtc", "best bus",
        "irctc", "railways", "railway", "train ticket",
        "fuel", "petrol", "diesel", "hp petrol", "iocl", "bpcl", "hp ",
        "parking", "fastag", "toll", "auto pay",
    ]),
    ("Travel", [
        "makemytrip", "cleartrip", "goibibo", "yatra", "airbnb",
        "oyo", "hotel booking", "airlines", "indigo", "air india",
        "spicejet", "vistara", "go first", "airport", "akasa",
    ]),
    ("Entertainment & Leisure", [
        "netflix", "hotstar", "disney", "spotify", "youtube premium",
        "amazon prime", "zee5", "sonyliv", "voot", "jiocinema",
        "apple music", "gaana", "wynk", "hungama",
        "pvr", "inox", "cinepolis", "book my show", "bookmyshow",
        "gaming", "steam", "playstation", "xbox", "google play",
    ]),
    ("Subscriptions & Memberships", [
        "subscription", "membership", "annual plan", "monthly plan",
        "linkedin", "notion", "dropbox", "adobe", "microsoft 365",
        "google one", "icloud", "gym", "cult fit", "unacademy",
        "openai", "chatgpt", "claude", "github copilot", "figma",
        "canva", "zoom", "slack", "atlassian", "grammarly",
    ]),
    ("Utilities & Bills", [
        "electricity", "water bill", "gas bill", "lpg", "indane",
        "hp gas", "bharat gas", "piped gas", "mseb", "bescom",
        "tata power", "adani electric",
        "jio", "airtel", "vodafone", "vi ", "bsnl", "idea ",
        "broadband", "internet bill", "dth", "tata sky", "dish tv",
        "mobile recharge", "recharge",
    ]),
    ("Healthcare & Wellness", [
        "apollo", "medplus", "netmeds", "1mg", "pharmeasy", "practo",
        "hospital", "clinic", "doctor", "pharmacy", "medical",
        "diagnostic", "pathology", "lab test", "healthspring",
        "dentist", "optician", "medicine", "tablet",
    ]),
    ("Education", [
        "school fee", "college fee", "tuition", "coaching",
        "byju", "vedantu", "toppr", "coursera", "udemy", "upgrad",
        "udacity", "simplilearn", "books", "stationery",
    ]),
    ("Shopping & Retail", [
        "amazon", "flipkart", "myntra", "ajio", "meesho", "nykaa",
        "jabong", "limeroad", "snapdeal", "paytm mall",
        "reliance digital", "croma", "vijay sales",
        "lifestyle", "westside", "pantaloons", "max fashion",
        "h&m", "zara", "nike", "adidas", "puma", "decathlon",
        "online shopping", "ecommerce",
    ]),
    ("Personal Care", [
        "salon", "spa", "haircut", "parlour", "parlor",
        "beauty", "laundry", "dry clean", "nykaa",
    ]),
    ("Transfers & Payments", [
        "neft", "rtgs", "imps", "upi transfer", "fund transfer",
        "self transfer", "own account",
    ]),
    ("Fees & Charges", [
        "bank charge", "service charge", "processing fee",
        "late fee", "penalty", "gst", "tax deducted", "tds",
        "annual fee", "joining fee", "atm charge",
    ]),
]


# ── Lookup helpers ───────────────────────────────────────────────────────────

def _build_name_to_id(db: Session) -> dict[str, int]:
    return {c.name: c.id for c in db.query(Category).all()}


_UPI_P2P_RE = re.compile(
    r'^upi[m]?/[a-z][a-z\s\.]+/\d{7,}',
    re.IGNORECASE,
)


def _match_category(description: str, name_to_id: dict[str, int]) -> tuple[int | None, float]:
    desc = description.lower()
    for cat_name, keywords in _RULES:
        for kw in keywords:
            if kw in desc:
                cat_id = name_to_id.get(cat_name)
                if cat_id:
                    return cat_id, 0.85
    # Detect P2P UPI payments (person-name after UPI/ prefix, then 9+ digit ref)
    if _UPI_P2P_RE.search(desc):
        cat_id = name_to_id.get("Transfers & Payments")
        if cat_id:
            return cat_id, 0.65
    # Fallback to "Other"
    other_id = name_to_id.get("Other")
    return other_id, 0.3


# ── Public entry point ───────────────────────────────────────────────────────

def categorize_document(doc_id: int, db: Session) -> int:
    txns = (
        db.query(Transaction)
        .filter(
            Transaction.document_id == doc_id,
            Transaction.category_id.is_(None),
        )
        .all()
    )

    if not txns:
        return 0

    name_to_id = _build_name_to_id(db)
    updated = 0

    for tx in txns:
        # Income: positive amount → Income category
        if tx.amount > 0:
            cat_id = name_to_id.get("Income")
            confidence = 0.9
        else:
            cat_id, confidence = _match_category(tx.description or "", name_to_id)

        if cat_id:
            tx.category_id = cat_id
            tx.confidence_score = confidence
            updated += 1

    db.commit()
    logger.info(f"Keyword-categorized {updated}/{len(txns)} transactions for doc={doc_id}")
    return updated
