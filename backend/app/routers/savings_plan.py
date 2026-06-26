import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.savings_plan import SavingsPlanResponse, GeneratePlanResponse
from app.services import savings_planner

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/savings-plan", tags=["savings-plan"])


@router.post("/generate", response_model=GeneratePlanResponse)
def generate_plan(db: Session = Depends(get_db)):
    """Generate a new AI savings plan. Consumes 1 LLM call (rate-limited at 50/day)."""
    try:
        plan = savings_planner.generate_plan(db)
        return GeneratePlanResponse(
            plan=SavingsPlanResponse.model_validate(plan),
            message="Plan generated successfully",
        )
    except RuntimeError as exc:
        logger.error(f"Savings plan generation failed: {exc}")
        raise HTTPException(status_code=502, detail=str(exc))
    except Exception as exc:
        logger.error(f"Unexpected error generating savings plan: {exc}")
        raise HTTPException(status_code=500, detail="Plan generation failed")


@router.get("/latest", response_model=SavingsPlanResponse | None)
def get_latest_plan(db: Session = Depends(get_db)):
    """Return the most recently generated savings plan, or null if none exists."""
    plan = savings_planner.get_latest_plan(db)
    if plan is None:
        return None
    return SavingsPlanResponse.model_validate(plan)


@router.get("/history", response_model=list[SavingsPlanResponse])
def list_plans(limit: int = 10, db: Session = Depends(get_db)):
    """List all saved savings plans, newest first."""
    from app.models.savings import SavingsPlan
    plans = (
        db.query(SavingsPlan)
        .order_by(SavingsPlan.generated_at.desc())
        .limit(limit)
        .all()
    )
    return [SavingsPlanResponse.model_validate(p) for p in plans]
