from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, field_validator

from app.models.transaction import MoodTag


class TransactionResponse(BaseModel):
    id: int
    document_id: int
    date: date
    transaction_time: Optional[str] = None
    description: str
    merchant_detail: Optional[str] = None
    amount: int           # paise, negative=expense
    amount_inr: Optional[int] = None
    balance_after: Optional[int] = None
    currency: str
    category_id: Optional[int] = None
    category_slug: Optional[str] = None    # resolved from join
    category_short_label: Optional[str] = None
    is_recurring: bool
    recurring_group_id: Optional[int] = None
    mood_tag: Optional[MoodTag] = None
    confidence_score: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TransactionUpdate(BaseModel):
    category_id: Optional[int] = None
    mood_tag: Optional[MoodTag] = None
    description: Optional[str] = None
    merchant_detail: Optional[str] = None


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    total: int
    limit: int
    offset: int
