import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.budget import BudgetGoal
from app.schemas.budget import (
    BudgetGoalCreate, BudgetGoalResponse, BudgetGoalUpdate, BudgetSuggestion,
)
from app.services.budget_service import enrich_goals, apply_rollover, suggest_budgets

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/budget", tags=["budget"])


def _current_period() -> str:
    today = date.today()
    return f"{today.year}-{today.month:02d}"


def _goal_or_404(db: Session, goal_id: int) -> BudgetGoal:
    g = db.get(BudgetGoal, goal_id)
    if not g:
        raise HTTPException(status_code=404, detail="Budget goal not found")
    return g


# ── list goals for a period ───────────────────────────────────────────────────

@router.get("/goals", response_model=list[BudgetGoalResponse])
def list_budget_goals(
    period: str = Query(default=""),
    db: Session = Depends(get_db),
):
    p = period or _current_period()
    goals = db.query(BudgetGoal).filter(BudgetGoal.period == p).all()
    return enrich_goals(db, goals, p)


# ── create / upsert a goal ────────────────────────────────────────────────────

@router.post("/goals", response_model=BudgetGoalResponse, status_code=201)
def create_budget_goal(body: BudgetGoalCreate, db: Session = Depends(get_db)):
    existing = (
        db.query(BudgetGoal)
        .filter(BudgetGoal.category_id == body.category_id, BudgetGoal.period == body.period)
        .first()
    )
    if existing:
        # upsert — update base_amount and recompute effective_amount
        existing.base_amount = body.base_amount
        existing.effective_amount = body.base_amount + existing.rollover_in
        existing.warning_threshold_pct = body.warning_threshold_pct
        db.commit()
        db.refresh(existing)
        return enrich_goals(db, [existing], body.period)[0]

    g = BudgetGoal(
        category_id=body.category_id,
        period=body.period,
        base_amount=body.base_amount,
        rollover_in=0,
        effective_amount=body.base_amount,
        warning_threshold_pct=body.warning_threshold_pct,
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return enrich_goals(db, [g], body.period)[0]


# ── update a goal ─────────────────────────────────────────────────────────────

@router.patch("/goals/{goal_id}", response_model=BudgetGoalResponse)
def update_budget_goal(goal_id: int, body: BudgetGoalUpdate, db: Session = Depends(get_db)):
    g = _goal_or_404(db, goal_id)
    if body.base_amount is not None:
        g.base_amount = body.base_amount
        g.effective_amount = body.base_amount + g.rollover_in
    if body.warning_threshold_pct is not None:
        g.warning_threshold_pct = body.warning_threshold_pct
    db.commit()
    db.refresh(g)
    return enrich_goals(db, [g], g.period)[0]


# ── delete a goal ─────────────────────────────────────────────────────────────

@router.delete("/goals/{goal_id}", status_code=204)
def delete_budget_goal(goal_id: int, db: Session = Depends(get_db)):
    g = _goal_or_404(db, goal_id)
    db.delete(g)
    db.commit()


# ── apply rollover ────────────────────────────────────────────────────────────

@router.post("/rollover")
def rollover_budget(
    from_period: str = Query(..., description="YYYY-MM source period"),
    to_period: str = Query(..., description="YYYY-MM destination period"),
    db: Session = Depends(get_db),
):
    count = apply_rollover(db, from_period, to_period)
    return {"rolled_over_goals": count, "from_period": from_period, "to_period": to_period}


# ── AI suggestion ─────────────────────────────────────────────────────────────

@router.post("/suggest", response_model=list[BudgetSuggestion])
def suggest_budget(
    n_months: int = Query(default=3, ge=1, le=6),
    db: Session = Depends(get_db),
):
    try:
        suggestions = suggest_budgets(db, n_months)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    if not suggestions:
        raise HTTPException(status_code=422, detail="Not enough spending history to suggest budgets.")
    return suggestions
