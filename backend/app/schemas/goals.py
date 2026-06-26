from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, model_validator


class SavingsGoalCreate(BaseModel):
    name: str
    goal_type: str = "general"   # general|seasonal_fund
    target_amount: int           # paise, > 0
    target_date: Optional[date] = None
    monthly_contribution: int = 0
    saved_so_far: int = 0
    linked_seasonal_label: Optional[str] = None

    @model_validator(mode="after")
    def validate_saved_so_far(self):
        if self.saved_so_far < 0 or self.saved_so_far > self.target_amount:
            raise ValueError("saved_so_far must be between 0 and target_amount")
        return self


class SavingsGoalUpdate(BaseModel):
    name: Optional[str] = None
    target_amount: Optional[int] = None
    target_date: Optional[date] = None
    monthly_contribution: Optional[int] = None
    saved_so_far: Optional[int] = None
    status: Optional[str] = None


class SavingsGoalResponse(BaseModel):
    id: int
    name: str
    goal_type: str
    target_amount: int
    target_date: Optional[date]
    monthly_contribution: int
    saved_so_far: int
    linked_seasonal_label: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime
    pct_complete: float = 0.0
    months_to_goal: Optional[int] = None

    model_config = {"from_attributes": True}
