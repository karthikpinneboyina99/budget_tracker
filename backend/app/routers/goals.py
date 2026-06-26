from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.savings import SavingsGoal
from app.schemas.goals import SavingsGoalCreate, SavingsGoalUpdate, SavingsGoalResponse

router = APIRouter(prefix="/goals", tags=["goals"])


def _enrich(goal: SavingsGoal) -> SavingsGoalResponse:
    pct = (goal.saved_so_far / goal.target_amount * 100) if goal.target_amount else 0.0
    remaining = goal.target_amount - goal.saved_so_far
    months = None
    if goal.monthly_contribution and goal.monthly_contribution > 0 and remaining > 0:
        months = -(-remaining // goal.monthly_contribution)  # ceiling div
    r = SavingsGoalResponse.model_validate(goal)
    r.pct_complete = round(pct, 1)
    r.months_to_goal = months
    return r


@router.get("", response_model=list[SavingsGoalResponse])
def list_goals(status: str | None = None, db: Session = Depends(get_db)):
    q = db.query(SavingsGoal)
    if status:
        q = q.filter(SavingsGoal.status == status)
    return [_enrich(g) for g in q.order_by(SavingsGoal.created_at.asc()).all()]


@router.post("", response_model=SavingsGoalResponse, status_code=201)
def create_goal(body: SavingsGoalCreate, db: Session = Depends(get_db)):
    goal = SavingsGoal(**body.model_dump())
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return _enrich(goal)


@router.patch("/{goal_id}", response_model=SavingsGoalResponse)
def update_goal(goal_id: int, body: SavingsGoalUpdate, db: Session = Depends(get_db)):
    goal = db.query(SavingsGoal).filter(SavingsGoal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Goal not found")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(goal, k, v)
    # Validate saved_so_far constraint
    if goal.saved_so_far < 0 or goal.saved_so_far > goal.target_amount:
        raise HTTPException(status_code=422, detail="saved_so_far must be 0 ≤ value ≤ target_amount")
    db.commit()
    db.refresh(goal)
    return _enrich(goal)


@router.delete("/{goal_id}", status_code=204)
def delete_goal(goal_id: int, db: Session = Depends(get_db)):
    goal = db.query(SavingsGoal).filter(SavingsGoal.id == goal_id).first()
    if not goal:
        raise HTTPException(status_code=404, detail="Goal not found")
    db.delete(goal)
    db.commit()
