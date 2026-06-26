import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.document import Document
from app.utils.file_validation import validate_file_mime

logger = logging.getLogger(__name__)
router = APIRouter(tags=["ingest"])

MIME_TO_FILETYPE = {
    "application/pdf": "pdf",
    "image/jpeg": "image",
    "image/png": "image",
    "image/heic": "image",
    "image/heif": "image",
    "text/csv": "csv",
    "text/plain": "csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "application/vnd.ms-excel": "xlsx",
}


class UploadResponse(BaseModel):
    id: int
    original_filename: str
    file_type: str
    processing_status: str
    requires_confirmation: bool = False
    scanned_pages: int | None = None
    message: str = ""


@router.post("/documents/upload", response_model=UploadResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db),
):
    # 1. Read content into memory
    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > settings.max_upload_mb:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f} MB). Limit is {settings.max_upload_mb} MB.",
        )

    # 2. Validate MIME type
    try:
        mime = validate_file_mime(content, file.filename or "upload")
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc))

    file_type = MIME_TO_FILETYPE.get(mime)
    if file_type is None:
        # Try extension fallback for plain text CSV
        ext = (file.filename or "").rsplit(".", 1)[-1].lower()
        if ext == "csv":
            file_type = "csv"
        else:
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported file type (detected MIME: {mime!r}). Accepted: PDF, JPEG, PNG, HEIC, CSV, XLSX.",
            )

    # 3. Save to disk
    unique_name = f"{uuid.uuid4().hex}_{Path(file.filename or 'upload').name}"
    dest = Path(settings.upload_dir) / unique_name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)

    # 4. Create Document record
    doc = Document(
        original_filename=file.filename or "upload",
        file_type=file_type,
        stored_path=str(dest),
        processing_status="pending",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    doc_id = doc.id

    # 5. Process: CSV/XLSX inline (fast, no LLM); others as background task
    if file_type in ("csv", "xlsx"):
        from app.services.document_parser import process_document
        process_document(doc_id, force_large=False)
        db.refresh(doc)
        return UploadResponse(
            id=doc.id,
            original_filename=doc.original_filename,
            file_type=doc.file_type,
            processing_status=doc.processing_status,
            message=f"Parsed {doc.transaction_count or 0} transactions.",
        )

    # PDF / image: run in background
    from app.services.document_parser import process_document
    background_tasks.add_task(process_document, doc_id, False)

    logger.info(f"Document id={doc_id} ({file_type}) queued for background processing")
    return UploadResponse(
        id=doc.id,
        original_filename=doc.original_filename,
        file_type=doc.file_type,
        processing_status="pending",
        message="Processing started — poll GET /api/v1/documents/{id} for status.",
    )
