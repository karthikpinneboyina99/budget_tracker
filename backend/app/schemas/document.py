from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    id: int
    original_filename: str
    file_type: str
    upload_timestamp: datetime
    processing_status: str
    error_message: Optional[str] = None
    page_count: Optional[int] = None
    is_scanned: bool = False
    transaction_count: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
