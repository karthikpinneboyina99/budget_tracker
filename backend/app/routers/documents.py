import logging
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.document import Document
from app.schemas.document import DocumentResponse, DocumentListResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=DocumentListResponse)
def list_documents(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    q = db.query(Document).order_by(Document.upload_timestamp.desc())
    total = q.count()
    items = q.offset(offset).limit(limit).all()
    return DocumentListResponse(items=items, total=total)


@router.get("/{doc_id}", response_model=DocumentResponse)
def get_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.delete("/{doc_id}", status_code=204)
def delete_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.processing_status == "processing":
        raise HTTPException(status_code=409, detail="Cannot delete a document that is currently processing")
    db.delete(doc)
    db.commit()


@router.post("/{doc_id}/retry", response_model=DocumentResponse)
def retry_document(
    doc_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.processing_status not in ("failed", "pending", "awaiting_confirmation"):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot retry a document with status '{doc.processing_status}'",
        )

    was_awaiting = doc.processing_status == "awaiting_confirmation"
    doc.processing_status = "pending"
    doc.error_message = None
    db.commit()
    db.refresh(doc)

    # Trigger background processing; force_large=True if user confirmed large scanned PDF
    from app.services.document_parser import process_document
    background_tasks.add_task(process_document, doc_id, was_awaiting)
    logger.info(f"Document id={doc_id} queued for retry (force_large={was_awaiting})")
    return doc
