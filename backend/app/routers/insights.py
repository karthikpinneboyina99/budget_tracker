from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.insights import (
    RestaurantsResponse, LifestyleCreepResponse, SeasonalSpikesResponse,
    HeatmapResponse, TimingResponse, HistogramResponse,
    NoSpendStreakResponse, RoundupSavingsResponse, MoodSpendResponse, CostPerMealResponse,
)
from app.services import restaurant_analytics, trend_insights, habit_insights, cashflow_forecast

router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("/restaurants", response_model=RestaurantsResponse)
def get_restaurants(db: Session = Depends(get_db)):
    return restaurant_analytics.get_restaurant_stats(db)


@router.get("/lifestyle-creep", response_model=LifestyleCreepResponse)
def get_lifestyle_creep(
    n_months: int = Query(default=6, ge=3, le=24),
    db: Session = Depends(get_db),
):
    return trend_insights.get_lifestyle_creep(db, n_months)


@router.get("/seasonal-spikes", response_model=SeasonalSpikesResponse)
def get_seasonal_spikes(db: Session = Depends(get_db)):
    return trend_insights.get_seasonal_spikes(db)


@router.get("/heatmap", response_model=HeatmapResponse)
def get_heatmap(db: Session = Depends(get_db)):
    return trend_insights.get_daily_heatmap(db)


@router.get("/timing", response_model=TimingResponse)
def get_timing(db: Session = Depends(get_db)):
    return trend_insights.get_timing_heatmap(db)


@router.get("/histogram", response_model=HistogramResponse)
def get_histogram(db: Session = Depends(get_db)):
    return trend_insights.get_category_histogram(db)


@router.get("/no-spend-streak", response_model=NoSpendStreakResponse)
def get_no_spend_streak(db: Session = Depends(get_db)):
    return habit_insights.get_no_spend_streak(db)


@router.get("/roundup-savings", response_model=RoundupSavingsResponse)
def get_roundup_savings(
    unit: int | None = Query(default=None, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    return habit_insights.get_roundup_savings(db, unit)


@router.get("/mood-spend", response_model=MoodSpendResponse)
def get_mood_spend(db: Session = Depends(get_db)):
    return habit_insights.get_mood_spend(db)


@router.get("/cost-per-meal", response_model=CostPerMealResponse)
def get_cost_per_meal(db: Session = Depends(get_db)):
    return habit_insights.get_cost_per_meal(db)


@router.get("/cashflow-forecast")
def get_cashflow_forecast(
    days: int = Query(default=30, ge=7, le=90),
    db: Session = Depends(get_db),
):
    return cashflow_forecast.get_cashflow_forecast(db, days)
