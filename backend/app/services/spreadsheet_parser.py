"""
CSV / Excel parser — zero LLM calls when column headers are recognizable.
Falls back to LLM extraction only when auto-detection fails.
"""
import logging
import re
from pathlib import Path
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)

# Lowercase column name sets for fuzzy header detection
_DATE_COLS   = {"date", "txn date", "txn. date", "transaction date", "value dt", "value date",
                "posted date", "booking date", "posting date"}
_DESC_COLS   = {"narration", "description", "particulars", "details", "transaction details",
                "transaction remarks", "description/narration", "remarks", "beneficiary", "merchant"}
_DEBIT_COLS  = {"debit", "withdrawal", "withdrawal amt", "withdrawal amount", "withdrawal amt.(inr)",
                "withdrawal amt. (inr )", "debit amount", "debit amt", "dr", "amount dr"}
_CREDIT_COLS = {"credit", "deposit", "deposit amt", "deposit amount", "deposit amt.(inr)",
                "deposit amt. (inr )", "credit amount", "credit amt", "cr", "amount cr"}
_AMOUNT_COLS = {"amount", "net amount", "txn amount", "transaction amount"}
_BAL_COLS    = {"balance", "closing balance", "balance (inr)", "closing balance (inr)",
                "closing balance(inr)", "available balance", "running balance"}


def _normalize(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).strip().lower())


def _find_col(df_cols: list[str], candidates: set[str]) -> Optional[str]:
    for col in df_cols:
        if _normalize(col) in candidates:
            return col
    return None


def _parse_amount(val) -> Optional[float]:
    if pd.isna(val):
        return None
    s = re.sub(r"[₹,\s]", "", str(val))
    try:
        return float(s)
    except ValueError:
        return None


def _parse_date(val) -> Optional[str]:
    if pd.isna(val):
        return None
    try:
        return pd.to_datetime(str(val), dayfirst=True).strftime("%Y-%m-%d")
    except Exception:
        return None


def parse_spreadsheet(stored_path: str) -> list[dict]:
    """
    Parse CSV or Excel file → list of transaction dicts (amounts in ₹, negative=expense).
    Raises ValueError if the file can't be parsed at all.
    """
    path = Path(stored_path)
    ext = path.suffix.lower()

    try:
        if ext in (".xlsx", ".xls"):
            df = pd.read_excel(stored_path, engine="openpyxl", header=None)
        else:
            df = pd.read_csv(stored_path, header=None, encoding="utf-8-sig", on_bad_lines="skip")
    except Exception as exc:
        raise ValueError(f"Could not read file {path.name!r}: {exc}") from exc

    # Find the header row (first row where at least 3 cells look like column names)
    header_idx = _detect_header_row(df)
    if header_idx is None:
        raise ValueError(
            f"Could not detect column headers in {path.name!r}. "
            "Ensure your CSV/Excel has a header row with columns like Date, Description, Debit, Credit."
        )

    df.columns = [str(c).strip() for c in df.iloc[header_idx]]
    df = df.iloc[header_idx + 1:].reset_index(drop=True)
    df = df.dropna(how="all")

    cols = list(df.columns)
    date_col  = _find_col(cols, _DATE_COLS)
    desc_col  = _find_col(cols, _DESC_COLS)
    debit_col = _find_col(cols, _DEBIT_COLS)
    cred_col  = _find_col(cols, _CREDIT_COLS)
    amt_col   = _find_col(cols, _AMOUNT_COLS)
    bal_col   = _find_col(cols, _BAL_COLS)

    if not (date_col and desc_col and (debit_col or cred_col or amt_col)):
        raise ValueError(
            f"Missing required columns in {path.name!r}. Found: {cols}. "
            "Need at least: Date, Description, and Debit or Credit (or Amount)."
        )

    txns: list[dict] = []
    for _, row in df.iterrows():
        date_str = _parse_date(row.get(date_col))
        if not date_str:
            continue

        desc = str(row.get(desc_col, "")).strip()
        if not desc or desc.lower() in ("nan", "none", ""):
            continue

        # Resolve amount
        amount: Optional[float] = None
        if amt_col:
            amount = _parse_amount(row.get(amt_col))
        elif debit_col or cred_col:
            debit  = _parse_amount(row.get(debit_col)) if debit_col else None
            credit = _parse_amount(row.get(cred_col))  if cred_col  else None
            # Both present: debit wins as negative if non-zero
            if debit and debit > 0:
                amount = -abs(debit)
            elif credit and credit > 0:
                amount = abs(credit)

        if amount is None:
            continue

        bal = _parse_amount(row.get(bal_col)) if bal_col else None

        txns.append({
            "date": date_str,
            "time": None,
            "description": desc,
            "merchant_detail": None,
            "amount": amount,
            "currency": "INR",
            "balance_after": bal,
        })

    logger.info(f"Spreadsheet parser extracted {len(txns)} transactions from {path.name!r}")
    return txns


def _detect_header_row(df: pd.DataFrame) -> Optional[int]:
    """Return the index of the first row that looks like a header (3+ recognizable column names)."""
    all_candidates = _DATE_COLS | _DESC_COLS | _DEBIT_COLS | _CREDIT_COLS | _AMOUNT_COLS | _BAL_COLS
    for i in range(min(10, len(df))):
        row_vals = [_normalize(str(v)) for v in df.iloc[i] if not pd.isna(v)]
        matches = sum(1 for v in row_vals if v in all_candidates)
        if matches >= 3:
            return i
    return None


def _llm_fallback(stored_path: str) -> list[dict]:
    """
    LLM fallback: read raw text and send to EXTRACTION_PROMPT.
    Only called when header auto-detection fails.
    """
    from app.services.openrouter_client import call_llm_for_json
    from app.utils.json_repair import repair_and_parse
    from app.prompts import EXTRACTION_PROMPT

    path = Path(stored_path)
    try:
        content = path.read_text(encoding="utf-8-sig", errors="replace")[:12000]
    except Exception as exc:
        raise ValueError(f"Cannot read {path.name!r} for LLM fallback: {exc}") from exc

    raw = call_llm_for_json(EXTRACTION_PROMPT.format(content=content))
    return repair_and_parse(raw)
