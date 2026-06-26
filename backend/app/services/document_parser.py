"""
document_parser.py — dispatcher + background task runner.

Flow:
  upload → Document saved with status=pending
  background task (process_document) → parse → save transactions → status=done
  For scanned PDFs > MAX_SCANNED_PDF_PAGES: status=awaiting_confirmation (user confirms → retry)
"""
import logging
from datetime import date as date_type
from typing import Optional

from pydantic import BaseModel, TypeAdapter, field_validator

from app.database import SessionLocal
from app.models.document import Document
from app.models.transaction import Transaction
from app.utils.money import rupees_to_paise

logger = logging.getLogger(__name__)


# ── Extraction result schema (validate LLM output before saving) ──

class ExtractedItem(BaseModel):
    date: Optional[str] = None
    time: Optional[str] = None
    description: str = ""
    merchant_detail: Optional[str] = None
    amount: float = 0.0          # rupees, negative=expense
    currency: str = "INR"
    balance_after: Optional[float] = None

    @field_validator("currency", mode="before")
    @classmethod
    def upper_currency(cls, v):
        return str(v).upper().strip() if v else "INR"

    @field_validator("description", mode="before")
    @classmethod
    def clean_desc(cls, v):
        return str(v).strip() if v else ""


_item_adapter = TypeAdapter(list[ExtractedItem])


def _validate_extraction(raw: list) -> list[ExtractedItem]:
    try:
        items = _item_adapter.validate_python(raw)
    except Exception as exc:
        logger.warning(f"Extraction validation error: {exc}")
        items = []
    return [i for i in items if i.description and i.amount != 0.0]


def _parse_date(s: Optional[str]) -> Optional[date_type]:
    if not s:
        return None
    from datetime import datetime
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _save_transactions(db, doc: Document, items: list[ExtractedItem]):
    for item in items:
        tx_date = _parse_date(item.date)
        if tx_date is None:
            from datetime import date
            tx_date = date.today()

        amount_paise = rupees_to_paise(item.amount)
        balance_paise = rupees_to_paise(item.balance_after) if item.balance_after is not None else None
        amount_inr = amount_paise if item.currency != "INR" else None

        db.add(Transaction(
            document_id=doc.id,
            date=tx_date,
            transaction_time=item.time,
            description=item.description[:512],
            merchant_detail=(item.merchant_detail or "")[:256] or None,
            amount=amount_paise,
            amount_inr=amount_inr,
            balance_after=balance_paise,
            currency=item.currency,
        ))

    db.commit()


def _dispatch_parse(doc: Document, force_large: bool = False) -> list[dict]:
    """Call the right parser for the document's file_type. Returns raw list of dicts."""
    ft = doc.file_type
    path = doc.stored_path

    if ft in ("csv", "xlsx"):
        from app.services.spreadsheet_parser import parse_spreadsheet
        return parse_spreadsheet(path)

    if ft == "pdf":
        from app.services.pdf_parser import parse_pdf
        return parse_pdf(path, force_large=force_large)

    if ft == "image":
        from app.services.image_parser import parse_image
        return parse_image(path)

    raise ValueError(f"Unsupported file_type: {ft!r}")


def process_document(doc_id: int, force_large: bool = False):
    """
    Background task: parse document and persist transactions.
    Gets its own DB session — safe to run in a thread/background task.
    """
    from app.services.pdf_parser import TooManyScannedPagesError

    db = SessionLocal()
    try:
        doc = db.get(Document, doc_id)
        if not doc:
            logger.error(f"process_document: doc_id={doc_id} not found")
            return

        doc.processing_status = "processing"
        db.commit()
        logger.info(f"Processing document id={doc_id} file_type={doc.file_type!r} force_large={force_large}")

        raw_list = _dispatch_parse(doc, force_large=force_large)
        items = _validate_extraction(raw_list)
        _save_transactions(db, doc, items)

        # Batch categorization (one LLM call per 100 transactions)
        try:
            from app.services.categorizer import categorize_document
            n_categorized = categorize_document(doc_id, db)
            logger.info(f"Categorized {n_categorized} transactions for doc={doc_id}")
        except Exception as exc:
            logger.warning(f"Categorization failed for doc={doc_id}: {exc}")

        doc.processing_status = "done"
        doc.transaction_count = len(items)
        db.commit()
        logger.info(f"Document id={doc_id} done: {len(items)} transactions saved")

    except TooManyScannedPagesError as exc:
        db.rollback()
        doc = db.get(Document, doc_id)
        if doc:
            doc.processing_status = "awaiting_confirmation"
            doc.page_count = exc.page_count
            doc.is_scanned = True
            doc.error_message = None
            db.commit()
        logger.warning(f"Document id={doc_id} needs confirmation: {exc.page_count} scanned pages")

    except Exception as exc:
        db.rollback()
        logger.exception(f"Document id={doc_id} processing failed: {exc}")
        doc = db.get(Document, doc_id)
        if doc:
            doc.processing_status = "failed"
            doc.error_message = str(exc)[:1024]
            db.commit()
    finally:
        db.close()
