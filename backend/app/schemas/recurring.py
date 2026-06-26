from datetime import date
from typing import Optional
from pydantic import BaseModel


class RecentTransaction(BaseModel):
    id: int
    date: date
    description: str
    amount: int  # paise


class RecurringGroupResponse(BaseModel):
    id: int
    merchant_normalized_name: str
    label: Optional[str]
    average_amount: int     # paise
    frequency: str
    first_seen_date: date
    last_seen_date: date
    status: str
    transaction_count: int = 0
    recent_transactions: list[RecentTransaction] = []


class RecurringGroupUpdate(BaseModel):
    label: Optional[str] = None
    status: Optional[str] = None   # active|cancel_candidate|cancelled|ignored
