from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class MerchantSuggestion(BaseModel):
    suggested_canonical: str
    variants: list[str]
    transaction_count: int


class MergeRequest(BaseModel):
    canonical_name: str
    variants: list[str]


class MerchantIdentityResponse(BaseModel):
    id: int
    canonical_name: str
    alias_descriptions: list[str]
    created_at: datetime

    model_config = {"from_attributes": True}
