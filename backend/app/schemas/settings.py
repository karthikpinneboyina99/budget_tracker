from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel


class AppSettingsResponse(BaseModel):
    id: int
    current_balance_override: Optional[int]
    current_balance_as_of: Optional[date]
    safety_buffer_amount: int
    home_meal_cost_estimate: int
    roundup_unit: int
    rollover_cap_multiplier: float
    discretionary_category_ids: list[int]
    mood_prompt_threshold_multiplier: float
    updated_at: datetime

    model_config = {"from_attributes": True}


class AppSettingsUpdate(BaseModel):
    current_balance_override: Optional[int] = None
    current_balance_as_of: Optional[date] = None
    safety_buffer_amount: Optional[int] = None
    home_meal_cost_estimate: Optional[int] = None
    roundup_unit: Optional[int] = None
    rollover_cap_multiplier: Optional[float] = None
    discretionary_category_ids: Optional[list[int]] = None
    mood_prompt_threshold_multiplier: Optional[float] = None
