import csv
import io
import shutil
import os
from datetime import date
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse, FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.transaction import Transaction
from app.models.category import Category
from app.config import settings

router = APIRouter(prefix="/export", tags=["export"])


@router.get("/transactions")
def export_transactions_csv(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
):
    """Export all transactions as CSV."""
    q = (
        db.query(Transaction, Category)
        .join(Category, Transaction.category_id == Category.id, isouter=True)
        .order_by(Transaction.date.desc())
    )
    if date_from:
        q = q.filter(Transaction.date >= date_from)
    if date_to:
        q = q.filter(Transaction.date <= date_to)
    rows = q.all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "date", "description", "merchant_detail", "amount_inr",
        "currency", "category", "mood_tag", "is_recurring",
    ])
    for tx, cat in rows:
        amount_inr = (tx.amount if tx.currency == "INR" else tx.amount_inr or 0) / 100
        writer.writerow([
            tx.id, tx.date, tx.description, tx.merchant_detail or "",
            f"{amount_inr:.2f}", tx.currency,
            cat.name if cat else "", tx.mood_tag.value if tx.mood_tag else "",
            tx.is_recurring,
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=spendlens_transactions.csv"},
    )


@router.get("/backup")
def backup_database():
    """Download a copy of the SQLite database file."""
    db_path = settings.database_url.replace("sqlite:///", "")
    if not os.path.exists(db_path):
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Database file not found")
    return FileResponse(
        db_path,
        media_type="application/octet-stream",
        filename="spendlens_backup.db",
    )
