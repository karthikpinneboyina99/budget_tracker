import logging

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.recurring import RecurringGroup
from app.models.transaction import Transaction
from app.schemas.recurring import RecurringGroupResponse, RecurringGroupUpdate, RecentTransaction
from app.services.recurring_detector import detect_and_save
from app.services.subscription_intel import get_overlaps, get_price_history

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/recurring", tags=["recurring"])

VALID_STATUSES = {"active", "cancel_candidate", "cancelled", "ignored"}


def _enrich(db: Session, group: RecurringGroup) -> dict:
    txs = (
        db.query(Transaction)
        .filter(Transaction.recurring_group_id == group.id)
        .order_by(Transaction.date.desc())
        .limit(5)
        .all()
    )
    count = (
        db.query(Transaction)
        .filter(Transaction.recurring_group_id == group.id)
        .count()
    )
    return {
        "id": group.id,
        "merchant_normalized_name": group.merchant_normalized_name,
        "label": group.label,
        "average_amount": group.average_amount,
        "frequency": group.frequency,
        "first_seen_date": group.first_seen_date,
        "last_seen_date": group.last_seen_date,
        "status": group.status,
        "transaction_count": count,
        "recent_transactions": [
            {"id": t.id, "date": t.date, "description": t.description, "amount": t.amount}
            for t in txs
        ],
    }


@router.get("/groups", response_model=list[RecurringGroupResponse])
def list_recurring_groups(
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(RecurringGroup).order_by(RecurringGroup.last_seen_date.desc())
    if status:
        q = q.filter(RecurringGroup.status == status)
    groups = q.all()
    return [_enrich(db, g) for g in groups]


@router.post("/detect", status_code=202)
def trigger_detection(
    use_llm: bool = Query(default=True),
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db),
):
    """Run recurring detection. use_llm=false skips LLM call (heuristics only)."""
    if background_tasks:
        from app.database import SessionLocal

        def _run():
            bdb = SessionLocal()
            try:
                count = detect_and_save(bdb, use_llm=use_llm)
                logger.info(f"Recurring detection complete: {count} groups")
            finally:
                bdb.close()

        background_tasks.add_task(_run)
        return {"status": "detection_started"}
    else:
        count = detect_and_save(db, use_llm=use_llm)
        return {"status": "done", "groups_found": count}


@router.patch("/groups/{group_id}", response_model=RecurringGroupResponse)
def update_recurring_group(
    group_id: int, body: RecurringGroupUpdate, db: Session = Depends(get_db)
):
    group = db.get(RecurringGroup, group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Recurring group not found")
    if body.label is not None:
        group.label = body.label.strip() or None
    if body.status is not None:
        if body.status not in VALID_STATUSES:
            raise HTTPException(status_code=422, detail=f"status must be one of {VALID_STATUSES}")
        group.status = body.status
    db.commit()
    db.refresh(group)
    return _enrich(db, group)


@router.get("/overlaps")
def list_overlaps(db: Session = Depends(get_db)):
    """Return subscription clusters where 2+ active groups overlap."""
    return get_overlaps(db)


@router.get("/groups/{group_id}/price-history")
def price_history(group_id: int, db: Session = Depends(get_db)):
    """Return full amount-over-time series + price drift flag for a recurring group."""
    return get_price_history(db, group_id)


@router.delete("/groups/{group_id}", status_code=204)
def delete_recurring_group(group_id: int, db: Session = Depends(get_db)):
    group = db.get(RecurringGroup, group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Recurring group not found")
    # Unmark transactions
    db.query(Transaction).filter(Transaction.recurring_group_id == group_id).update(
        {"is_recurring": False, "recurring_group_id": None}
    )
    db.delete(group)
    db.commit()
