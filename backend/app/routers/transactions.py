import logging
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.transaction import Transaction
from app.models.category import Category
from app.schemas.transaction import TransactionResponse, TransactionUpdate, TransactionListResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/transactions", tags=["transactions"])


def _enrich(tx: Transaction, db: Session) -> dict:
    """Attach category_slug and category_short_label to a transaction dict."""
    d = {c.name: getattr(tx, c.name) for c in tx.__table__.columns}
    d["category_slug"] = None
    d["category_short_label"] = None
    if tx.category_id:
        cat = db.get(Category, tx.category_id)
        if cat:
            d["category_slug"] = cat.slug
            d["category_short_label"] = cat.short_label
    return d


@router.get("", response_model=TransactionListResponse)
def list_transactions(
    document_id: Optional[int] = None,
    category_slug: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    currency: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(default=50, le=500),
    offset: int = 0,
    db: Session = Depends(get_db),
):
    q = db.query(Transaction).order_by(Transaction.date.desc(), Transaction.id.desc())

    if document_id is not None:
        q = q.filter(Transaction.document_id == document_id)
    if date_from:
        q = q.filter(Transaction.date >= date_from)
    if date_to:
        q = q.filter(Transaction.date <= date_to)
    if currency:
        q = q.filter(Transaction.currency == currency.upper())
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            Transaction.description.ilike(term)
            | Transaction.merchant_detail.ilike(term)
        )
    if category_slug:
        cat = db.query(Category).filter(Category.slug == category_slug).first()
        if not cat:
            raise HTTPException(status_code=404, detail=f"Category '{category_slug}' not found")
        q = q.filter(Transaction.category_id == cat.id)

    total = q.count()
    rows = q.offset(offset).limit(limit).all()
    items = [TransactionResponse.model_validate(_enrich(tx, db)) for tx in rows]
    return TransactionListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{tx_id}", response_model=TransactionResponse)
def get_transaction(tx_id: int, db: Session = Depends(get_db)):
    tx = db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return TransactionResponse.model_validate(_enrich(tx, db))


@router.patch("/{tx_id}", response_model=TransactionResponse)
def update_transaction(tx_id: int, body: TransactionUpdate, db: Session = Depends(get_db)):
    tx = db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if body.category_id is not None:
        if not db.get(Category, body.category_id):
            raise HTTPException(status_code=404, detail=f"Category id={body.category_id} not found")
        tx.category_id = body.category_id

    if body.mood_tag is not None:
        tx.mood_tag = body.mood_tag

    if body.description is not None:
        tx.description = body.description.strip()

    if body.merchant_detail is not None:
        tx.merchant_detail = body.merchant_detail.strip() or None

    db.commit()
    db.refresh(tx)
    return TransactionResponse.model_validate(_enrich(tx, db))


@router.delete("/{tx_id}", status_code=204)
def delete_transaction(tx_id: int, db: Session = Depends(get_db)):
    tx = db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    db.delete(tx)
    db.commit()
