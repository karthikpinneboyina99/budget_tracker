import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.schemas.common import HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as exc:
        logger.error(f"DB health check failed: {exc}")
        db_status = "error"

    stalled = 0
    try:
        from app.models.document import Document
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=5)
        stalled = db.query(Document).filter(
            Document.processing_status == "processing",
            Document.upload_timestamp < cutoff,
        ).count()
    except Exception:
        pass

    return HealthResponse(status="ok", db=db_status, stalled_documents=stalled)
