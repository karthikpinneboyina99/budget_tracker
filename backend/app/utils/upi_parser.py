"""
UPI / bank description parser.
Extracts a clean display name and optional category hint from raw transaction strings.
Format handled: "UPI/DR/[txnid]/[NAME]/[BANK]/[UPIVPA]/[APP]"
"""
import re
from typing import Optional

SKIP_TOKENS = frozenset({
    "upi", "upim", "dr", "cr", "imps", "neft", "rtgs",
    "payment", "payme", "pay", "razorpay", "payviarazorpay",
    "payvirazorpay", "phonepe", "gpay", "googlepay", "bhim",
    "transfer", "from", "to", "via", "ref", "txn", "auto",
})

BANK_CODES = frozenset({
    "yesb", "hdfc", "sbin", "sbi", "icic", "utib", "punb", "kkbk",
    "idfb", "barb", "axis", "kotak", "idbi", "pnb", "ubin",
    "cbin", "cnrb", "ratn", "scbl", "hsbc", "ciub", "kvbl",
    "fdrl", "ioba", "andb", "bkid", "fino", "airp", "jsfb",
    "sibl", "tmbl", "esaf", "dcbl", "ujvn", "paytm",
})

KNOWN_MERCHANTS: dict[str, tuple[str, str]] = {
    "swiggy":      ("Swiggy",          "Food Delivery"),
    "zomato":      ("Zomato",          "Food Delivery"),
    "blinkit":     ("Blinkit",         "Groceries"),
    "grofers":     ("Blinkit",         "Groceries"),
    "zepto":       ("Zepto",           "Groceries"),
    "bigbasket":   ("BigBasket",       "Groceries"),
    "jiomart":     ("JioMart",         "Groceries"),
    "dunzo":       ("Dunzo",           "Food Delivery"),
    "airtel":      ("Airtel",          "Utilities"),
    "vodafone":    ("Vodafone",        "Utilities"),
    "netflix":     ("Netflix",         "Entertainment"),
    "hotstar":     ("Disney+ Hotstar", "Entertainment"),
    "disney":      ("Disney+ Hotstar", "Entertainment"),
    "spotify":     ("Spotify",         "Entertainment"),
    "youtube":     ("YouTube",         "Entertainment"),
    "openai":      ("OpenAI",          "Subscriptions"),
    "google":      ("Google",          "Subscriptions"),
    "amazon":      ("Amazon",          "Shopping"),
    "flipkart":    ("Flipkart",        "Shopping"),
    "myntra":      ("Myntra",          "Shopping"),
    "uber":        ("Uber",            "Transport"),
    "ola":         ("Ola",             "Transport"),
    "rapido":      ("Rapido",          "Transport"),
    "irctc":       ("IRCTC",           "Travel"),
    "makemytrip":  ("MakeMyTrip",      "Travel"),
    "goibibo":     ("Goibibo",         "Travel"),
    # EMI / loan / insurance — common in auto-debit descriptions
    "bajaj fin":   ("Bajaj Finance",   "Fees & Charges"),
    "bajaj elec":  ("Bajaj Finance",   "Fees & Charges"),
    "lic":         ("LIC Premium",     "Fees & Charges"),
    "nps":         ("NPS Contribution","Transfers & Payments"),
    "epfo":        ("EPFO / PF",       "Transfers & Payments"),
    # Credit card issuers — payment descriptions like "SBI CREDIT CARD PAYMENT"
    "sbi credit":  ("SBI Credit Card", "Fees & Charges"),
    "hdfc credit": ("HDFC Credit Card", "Fees & Charges"),
    "axis credit": ("Axis Credit Card", "Fees & Charges"),
    "icici credit":("ICICI Credit Card","Fees & Charges"),
    "kotak credit":("Kotak Credit Card","Fees & Charges"),
    # Common Hyderabad utilities (appear truncated in UPI)
    "hmwssb":      ("HMWSSB (Water)",  "Utilities"),
    "tsspdcl":     ("TSSPDCL (Power)", "Utilities"),
    "spdcl":       ("SPDCL (Power)",   "Utilities"),
}

# Credit card payment fallback pattern
_CREDIT_CARD_RE = re.compile(r'credit\s+card', re.IGNORECASE)
_BANK_CC_RE = re.compile(
    r'^(\d+\s+)?(sbi|hdfc|axis|icici|kotak|citi|amex|hsbc|indus|yes|rbl|bob|pnb)\b.*credit',
    re.IGNORECASE
)

_DIGIT_RE = re.compile(r"\d")
_PURE_DIGIT_RE = re.compile(r"^\d+$")
# Leading honorific/indicator: "DR " or "MR " or "MRS " or "MS " before a name
_HONORIFIC_RE = re.compile(r"^(dr|mr|mrs|ms|prof|rev)\s+", re.IGNORECASE)


def _title_case(s: str) -> str:
    return " ".join(w.capitalize() for w in re.split(r"[\s./]+", s.strip()) if w)


def _is_skippable(token: str) -> bool:
    t = token.strip()
    if not t or len(t) <= 1:
        return True
    tl = t.lower()
    if _PURE_DIGIT_RE.match(t):
        return True
    if "@" in t:
        return True
    # Whole-token stop word (NOT word-level — avoids skipping "DR SAYAN")
    if tl in SKIP_TOKENS:
        return True
    # 4-letter bank code (YESB, HDFC, SBIN, KKBK…)
    if len(t) == 4 and tl in BANK_CODES:
        return True
    # Alphanumeric transaction ref: 6+ chars with 2+ digits (Q845755731, Payme175…)
    digit_count = len(_DIGIT_RE.findall(t))
    if len(t) >= 6 and digit_count >= 2:
        return True
    return False


def _clean_name_token(token: str) -> str:
    """Strip leading debit/credit indicators and honorifics from a name token."""
    cleaned = _HONORIFIC_RE.sub("", token.strip()).strip()
    return cleaned if cleaned else token.strip()


def extract_name(description: str) -> tuple[str, Optional[str]]:
    """
    Parse a bank transaction description.
    Returns (display_name, category_hint).
    category_hint is the inferred category for known merchants; None for people.
    """
    # Normalize: collapse newlines/tabs that banks embed in descriptions
    raw = re.sub(r"[\r\n\t]+", " ", description).strip()
    if not raw:
        return "Unknown", None

    raw_lower = raw.lower()

    # Known merchant / credit card check (scan whole string)
    for merchant_key, (display_name, category) in KNOWN_MERCHANTS.items():
        if merchant_key in raw_lower:
            return display_name, category

    # Generic credit card pattern not covered above
    if _CREDIT_CARD_RE.search(raw) or _BANK_CC_RE.match(raw):
        return "Credit Card Payment", "Fees & Charges"

    # ECS / auto-debit formats: "OTHPOS<ref><MERCHANT>" or "ACH/<ref>/<MERCHANT>"
    m = re.match(r'^(?:OTHPOS|ACHDR|ECSDR|SI|NB)\d*[\s/]*(.*)', raw, re.IGNORECASE)
    if m and m.group(1):
        raw = m.group(1).strip()
        raw_lower = raw.lower()
        for merchant_key, (display_name, category) in KNOWN_MERCHANTS.items():
            if merchant_key in raw_lower:
                return display_name, category

    # Token-based extraction: split on "/" and filter skippable segments
    parts = [p.strip() for p in raw.split("/") if p.strip()]
    meaningful = [p for p in parts if not _is_skippable(p)]

    if not meaningful:
        # All tokens were noise — classify by format rather than dump raw string
        if re.match(r"^UPI[M]?/", raw, re.IGNORECASE):
            return "UPI Transfer", "Transfers & Payments"
        if re.match(r"^(NEFT|IMPS|RTGS)/", raw, re.IGNORECASE):
            return "Bank Transfer", "Transfers & Payments"
        if re.match(r"^\d", raw):
            return "Bank Transfer", "Transfers & Payments"
        return _title_case(raw[:28]) or "Unknown", None

    raw_name = _clean_name_token(meaningful[0])
    name = _title_case(raw_name[:32])
    return name, None
