from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, field_validator


class BudgetGoalCreate(BaseModel):
    category_id: int
    period: str          # YYYY-MM
    base_amount: int     # paise
    warning_threshold_pct: int = 80

    @field_validator("period")
    @classmethod
    def valid_period(cls, v: str) -> str:
        import re
        if not re.fullmatch(r"\d{4}-\d{2}", v):
            raise ValueError("period must be YYYY-MM")
        return v

    @field_validator("base_amount")
    @classmethod
    def positive_amount(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("base_amount must be positive")
        return v


class BudgetGoalUpdate(BaseModel):
    base_amount: Optional[int] = None
    warning_threshold_pct: Optional[int] = None


class BudgetGoalResponse(BaseModel):
    id: int
    category_id: int
    category_slug: Optional[str] = None
    category_short_label: Optional[str] = None
    category_name: Optional[str] = None
    period: str
    base_amount: int
    rollover_in: int
    effective_amount: int
    warning_threshold_pct: int
    actual_spend_paise: int = 0
    pct_used: float = 0.0
    status: str = "ok"           # ok | warning | over
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BudgetSuggestion(BaseModel):
    category: str
    category_id: Optional[int] = None
    suggested_monthly_budget: int   # paise
    rationale: str
