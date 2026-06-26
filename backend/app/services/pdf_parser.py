"""
PDF parser — fully local, no LLM.

Text PDFs  → pdfplumber table extraction, then regex fallback on raw text.
Scanned PDFs → pytesseract OCR (requires `brew install tesseract`), then same parsing.
"""
import logging
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

_SCANNED_THRESHOLD_CHARS = 50
_SCANNED_RATIO_THRESHOLD = 0.5


class TooManyScannedPagesError(Exception):
    def __init__(self, page_count: int):
        self.page_count = page_count
        super().__init__(f"Scanned PDF has {page_count} pages")


# ── Column header detection ──────────────────────────────────────────────────

_DATE_KEYS   = {"date", "dt", "txn date", "posting date", "transaction date",
                "value date", "value dt", "booking date", "trans date"}
_DESC_KEYS   = {"narration", "description", "particulars", "remarks", "details",
                "narr", "txn details", "transaction details", "transaction remarks",
                "chq details", "transaction narration", "particulars/narration"}
_DEBIT_KEYS  = {"debit", "withdrawal", "dr", "dr amount", "withdrawal amt",
                "debit amount", "dr.", "amount (dr)", "debit(inr)", "withdrawal amount"}
_CREDIT_KEYS = {"credit", "deposit", "cr", "cr amount", "deposit amt",
                "credit amount", "cr.", "amount (cr)", "credit(inr)", "deposit amount"}
_AMOUNT_KEYS = {"amount", "amt", "transaction amount"}
_TYPE_KEYS   = {"type", "cr/dr", "dr/cr", "debit/credit", "transaction type", "tran type"}
_BALANCE_KEYS = {"balance", "closing balance", "available balance", "bal",
                 "running balance", "balance (inr)"}


def _col_type(header: str) -> Optional[str]:
    h = header.lower().strip().replace("\n", " ")
    if h in _DATE_KEYS:    return "date"
    if h in _DESC_KEYS:    return "description"
    if h in _DEBIT_KEYS:   return "debit"
    if h in _CREDIT_KEYS:  return "credit"
    if h in _AMOUNT_KEYS:  return "amount"
    if h in _TYPE_KEYS:    return "type"
    if h in _BALANCE_KEYS: return "balance"
    # fuzzy fallbacks
    if any(k in h for k in ("date", " dt")):               return "date"
    if any(k in h for k in ("narr", "desc", "part", "remark", "detail")): return "description"
    if any(k in h for k in ("debit", "withdraw", " dr")):  return "debit"
    if any(k in h for k in ("credit", "deposit", " cr")):  return "credit"
    if "amount" in h or "amt" in h:                        return "amount"
    if "balance" in h or " bal" in h:                      return "balance"
    return None


# ── Amount / date helpers ────────────────────────────────────────────────────

def _parse_amount(s: Optional[str]) -> Optional[float]:
    if not s:
        return None
    s = str(s).strip().replace(",", "").replace("₹", "").replace("INR", "").replace("\xa0", "")
    s = re.sub(r"\s+", "", s)
    if not s or s in ("-", "--", "nil", "Nil", "NIL"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _parse_date_str(s: Optional[str]) -> Optional[str]:
    if not s:
        return None
    s = str(s).strip()
    patterns = [
        (r"\d{2}[/-]\d{2}[/-]\d{4}", "%d/%m/%Y"),
        (r"\d{4}[/-]\d{2}[/-]\d{2}", "%Y-%m-%d"),
        (r"\d{2}[/-]\d{2}[/-]\d{2}$", "%d/%m/%y"),
        (r"\d{2}\s+[A-Za-z]{3}\s+\d{4}", "%d %b %Y"),
        (r"[A-Za-z]{3}\s+\d{2},?\s+\d{4}", "%b %d %Y"),
    ]
    from datetime import datetime
    for pattern, fmt in patterns:
        m = re.search(pattern, s)
        if m:
            raw = m.group(0).replace("-", "/")
            try:
                d = datetime.strptime(raw, fmt.replace("-", "/"))
                return d.strftime("%Y-%m-%d")
            except ValueError:
                try:
                    d = datetime.strptime(m.group(0), fmt)
                    return d.strftime("%Y-%m-%d")
                except ValueError:
                    continue
    return None


# ── Table parsing ────────────────────────────────────────────────────────────

def _parse_table(rows: list[list]) -> list[dict]:
    if not rows or len(rows) < 2:
        return []

    # Detect header row (first row with ≥2 recognised column types)
    header_idx = None
    col_map: dict[str, int] = {}

    for ri, row in enumerate(rows[:10]):
        if not row:
            continue
        types = [_col_type(str(c or "")) for c in row]
        recognised = {t: i for i, t in enumerate(types) if t and t != "balance"}
        if len(recognised) >= 2 and ("date" in recognised or "description" in recognised):
            header_idx = ri
            # also capture balance column
            for i, t in enumerate(types):
                if t == "balance" and "balance" not in recognised:
                    recognised["balance"] = i
            col_map = recognised
            break

    if header_idx is None:
        return []

    has_debit   = "debit"  in col_map
    has_credit  = "credit" in col_map
    has_amount  = "amount" in col_map
    has_type    = "type"   in col_map
    has_balance = "balance" in col_map
    has_date    = "date"   in col_map
    has_desc    = "description" in col_map

    txns = []
    for row in rows[header_idx + 1:]:
        if not row or all(not c for c in row):
            continue

        def cell(key: str) -> str:
            idx = col_map.get(key)
            if idx is None or idx >= len(row):
                return ""
            return str(row[idx] or "").strip()

        date_str = _parse_date_str(cell("date")) if has_date else None
        desc     = cell("description")           if has_desc else ""
        balance  = _parse_amount(cell("balance")) if has_balance else None

        if has_debit and has_credit:
            debit_val  = _parse_amount(cell("debit"))
            credit_val = _parse_amount(cell("credit"))
            if debit_val and debit_val > 0:
                amount = -debit_val
            elif credit_val and credit_val > 0:
                amount = credit_val
            else:
                continue
        elif has_amount:
            raw_amount = _parse_amount(cell("amount"))
            if raw_amount is None:
                continue
            type_str = cell("type").upper() if has_type else ""
            if "CR" in type_str:
                amount = abs(raw_amount)
            else:
                amount = -abs(raw_amount)
        else:
            continue

        if not desc and not date_str:
            continue

        txn: dict = {
            "description": desc[:256] or "Transaction",
            "amount": amount,
            "currency": "INR",
        }
        if date_str:
            txn["date"] = date_str
        if balance is not None:
            txn["balance_after"] = balance
        txns.append(txn)

    return txns


# ── Text / regex fallback ────────────────────────────────────────────────────

_TX_REGEX = re.compile(
    r"(?P<date>\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+[A-Za-z]{3}\s+\d{4})"
    r"[ \t]+"
    r"(?P<desc>[A-Za-z0-9@/\-_&'.,:*# ]{5,80}?)"
    r"[ \t]+"
    r"(?P<amount>[\d,]+\.\d{2})"
    r"(?:[ \t]+(?P<balance>[\d,]+\.\d{2}))?",
    re.IGNORECASE,
)


def _parse_text(text: str) -> list[dict]:
    txns = []
    for m in _TX_REGEX.finditer(text):
        date_str = _parse_date_str(m.group("date"))
        desc = re.sub(r"\s+", " ", m.group("desc")).strip()
        amount = _parse_amount(m.group("amount"))
        if amount is None or not desc or len(desc) < 3:
            continue
        txn: dict = {"description": desc, "amount": -amount, "currency": "INR"}
        if date_str:
            txn["date"] = date_str
        bal = _parse_amount(m.group("balance"))
        if bal is not None:
            txn["balance_after"] = bal
        txns.append(txn)
    return txns


# ── Scanned PDF via OCR ──────────────────────────────────────────────────────

def _parse_scanned_pdf(stored_path: str, force_large: bool, total_pages: int) -> list[dict]:
    from app.config import settings

    if total_pages > settings.max_scanned_pdf_pages and not force_large:
        raise TooManyScannedPagesError(total_pages)

    try:
        import pytesseract  # noqa: F401
    except ImportError:
        raise RuntimeError(
            "Scanned PDF detected but pytesseract is not installed. "
            "Install with: pip install pytesseract && brew install tesseract"
        )

    import fitz
    from PIL import Image
    import pytesseract

    doc = fitz.open(stored_path)
    all_text = ""
    for page in doc:
        mat = page.get_pixmap(dpi=200)
        img = Image.frombytes("RGB", [mat.width, mat.height], mat.samples)
        all_text += pytesseract.image_to_string(img, config="--oem 3 --psm 6") + "\n\n"
    doc.close()

    txns = _parse_text(all_text)
    logger.info(f"OCR extracted {len(txns)} transactions from scanned PDF ({total_pages} pages)")
    return txns


# ── Public entry point ───────────────────────────────────────────────────────

def parse_pdf(stored_path: str, force_large: bool = False) -> list[dict]:
    """
    Parse a PDF → list of transaction dicts (amounts in ₹, negative = expense).
    No LLM — pdfplumber table extraction, regex fallback, OCR for scanned.
    """
    import pdfplumber

    path = Path(stored_path)
    logger.info(f"Parsing PDF {path.name!r} (local mode)")

    with pdfplumber.open(stored_path) as pdf:
        page_texts  = [p.extract_text() or "" for p in pdf.pages]
        total_pages = len(page_texts)

        scanned_count = sum(1 for t in page_texts if len(t.strip()) < _SCANNED_THRESHOLD_CHARS)
        is_scanned = (scanned_count / max(total_pages, 1)) >= _SCANNED_RATIO_THRESHOLD

        if is_scanned:
            logger.info(f"Scanned PDF: {scanned_count}/{total_pages} pages image-only → OCR")
            return _parse_scanned_pdf(stored_path, force_large, total_pages)

        # 1. Table extraction (works perfectly for digital bank statements)
        all_txns: list[dict] = []
        for page in pdf.pages:
            for table in page.extract_tables():
                all_txns.extend(_parse_table(table))

        if all_txns:
            logger.info(f"Table extraction: {len(all_txns)} transactions from {path.name!r}")
            return all_txns

        # 2. Regex on plain text
        full_text = "\n\n".join(page_texts)
        txns = _parse_text(full_text)
        logger.info(f"Regex fallback: {len(txns)} transactions from {path.name!r}")
        return txns
