from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel


class RecommendationItem(BaseModel):
    category: str
    action: str
    rationale: str
    estimated_monthly_savings_paise: int


class BudgetLineItem(BaseModel):
    category: str
    current_spend_paise: int
    suggested_budget_paise: int


class BudgetRecapItem(BaseModel):
    category: str
    budgeted_paise: int
    actual_paise: int
    variance_paise: int
    note: str


class SavingsPlanResponse(BaseModel):
    id: int
    generated_at: datetime
    period_start: date
    period_end: date
    total_income: int
    total_expenses: int
    summary_text: str
    recommendations: list[RecommendationItem]
    suggested_monthly_budget: list[BudgetLineItem]
    budget_recap: list[BudgetRecapItem]
    projected_total_monthly_savings: int

    model_config = {"from_attributes": True}


class GeneratePlanResponse(BaseModel):
    plan: SavingsPlanResponse
    message: str = "Plan generated successfully"
