"""Tests for insights services and API endpoints (Phase 8)."""
import pytest
from datetime import date
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.main import app
from app.database import Base, get_db
from app.models.document import Document
from app.models.transaction import Transaction, MoodTag
from app.models.category import Category
from app.models.settings_model import AppSettings
from app.services.category_seeder import seed_categories
from app.services.restaurant_analytics import get_restaurant_stats
from app.services.trend_insights import get_lifestyle_creep, get_daily_heatmap
from app.services.habit_insights import (
    get_no_spend_streak, get_roundup_savings, get_mood_spend, get_cost_per_meal,
)

TEST_DB_URL = "sqlite:///./storage/test_insights.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSession = sessionmaker(bind=engine)

client = TestClient(app)


def override_get_db():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_db():
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.create_all(engine)
    db = TestSession()
    seed_categories(db)
    db.add(Document(
        original_filename="test.csv", file_type="csv",
        stored_path="./x.csv", processing_status="done",
    ))
    db.commit()
    db.close()
    yield
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


@pytest.fixture
def db() -> Session:
    session = TestSession()
    try:
        yield session
    finally:
        session.close()


# ── helpers ───────────────────────────────────────────────────────────────────

def make_tx(db: Session, *, amount: int, cat_id: int | None = None,
            date_: date = date(2025, 6, 15), desc="Test tx",
            merchant_detail: str | None = None, mood=None, time_: str | None = None):
    tx = Transaction(
        document_id=1,
        date=date_,
        amount=amount,
        currency="INR",
        category_id=cat_id,
        description=desc,
        merchant_detail=merchant_detail,
        mood_tag=mood,
        transaction_time=time_,
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


def get_cat_id(db: Session, slug: str) -> int | None:
    c = db.query(Category).filter(Category.slug == slug).first()
    return c.id if c else None


def get_any_expense_cat_id(db: Session) -> int:
    c = db.query(Category).filter(Category.type == "expense").first()
    assert c, "No expense category found"
    return c.id


# ── restaurant analytics ──────────────────────────────────────────────────────

def test_restaurant_stats_empty(db: Session):
    result = get_restaurant_stats(db)
    assert result["total_orders"] == 0
    assert result["restaurants"] == []


def test_restaurant_stats_groups_by_merchant_detail(db: Session):
    cat_id = get_cat_id(db, "online_food_delivery")
    make_tx(db, amount=-25000, cat_id=cat_id, merchant_detail="Burger King", date_=date(2025, 5, 1))
    make_tx(db, amount=-30000, cat_id=cat_id, merchant_detail="Burger King", date_=date(2025, 5, 10))
    make_tx(db, amount=-15000, cat_id=cat_id, merchant_detail="Dominos", date_=date(2025, 5, 5))

    result = get_restaurant_stats(db)
    names = [r["name"] for r in result["restaurants"]]
    assert "Burger King" in names
    bk = next(r for r in result["restaurants"] if r["name"] == "Burger King")
    assert bk["order_count"] == 2
    assert bk["total_spend_paise"] == 55000


def test_restaurant_stats_fuzzy_merges(db: Session):
    cat_id = get_cat_id(db, "online_food_delivery")
    make_tx(db, amount=-20000, cat_id=cat_id, merchant_detail="Meghana Foods", date_=date(2025, 6, 1))
    make_tx(db, amount=-22000, cat_id=cat_id, merchant_detail="Meghana foods", date_=date(2025, 6, 5))

    result = get_restaurant_stats(db)
    # Both should merge into one canonical entry with 2 orders
    total_orders = sum(r["order_count"] for r in result["restaurants"])
    assert total_orders == 2
    assert len(result["restaurants"]) == 1  # merged


def test_restaurant_avg_order(db: Session):
    cat_id = get_cat_id(db, "online_food_delivery")
    make_tx(db, amount=-40000, cat_id=cat_id, merchant_detail="Pizza Hut", date_=date(2025, 7, 1))
    make_tx(db, amount=-60000, cat_id=cat_id, merchant_detail="Pizza Hut", date_=date(2025, 7, 15))

    result = get_restaurant_stats(db)
    ph = next((r for r in result["restaurants"] if r["name"] == "Pizza Hut"), None)
    assert ph is not None
    assert ph["average_order_paise"] == 50000


def test_restaurant_monthly_breakdown(db: Session):
    cat_id = get_cat_id(db, "online_food_delivery")
    make_tx(db, amount=-20000, cat_id=cat_id, merchant_detail="KFC", date_=date(2025, 4, 10))
    make_tx(db, amount=-25000, cat_id=cat_id, merchant_detail="KFC", date_=date(2025, 5, 10))

    result = get_restaurant_stats(db)
    kfc = next((r for r in result["restaurants"] if r["name"] == "KFC"), None)
    assert kfc is not None
    periods = [m["period"] for m in kfc["monthly_spend"]]
    assert "2025-04" in periods
    assert "2025-05" in periods


# ── lifestyle creep ───────────────────────────────────────────────────────────

def test_lifestyle_creep_not_enough_data(db: Session):
    result = get_lifestyle_creep(db)
    assert result["creep_detected"] is False
    assert result["expense_slope"] == 0.0
    assert result["monthly_expense_growth_rate"] == 0.0


def test_lifestyle_creep_flat_spending(db: Session):
    cat_id = get_any_expense_cat_id(db)
    for month in range(1, 7):
        make_tx(db, amount=-50000, cat_id=cat_id, date_=date(2025, month, 10))
    result = get_lifestyle_creep(db, n_months=6)
    assert "expense_slope" in result
    assert "creep_detected" in result


def test_lifestyle_creep_rising_expenses(db: Session):
    cat_id = get_any_expense_cat_id(db)
    for i, month in enumerate(range(1, 7), start=1):
        make_tx(db, amount=-(50000 + i * 20000), cat_id=cat_id, date_=date(2025, month, 10))
    result = get_lifestyle_creep(db, n_months=6)
    assert result["expense_slope"] > 0


# ── daily heatmap ─────────────────────────────────────────────────────────────

def test_daily_heatmap_empty(db: Session):
    result = get_daily_heatmap(db)
    assert result["days"] == []


def test_daily_heatmap_aggregates(db: Session):
    cat_id = get_any_expense_cat_id(db)
    make_tx(db, amount=-10000, cat_id=cat_id, date_=date(2025, 8, 1))
    make_tx(db, amount=-20000, cat_id=cat_id, date_=date(2025, 8, 1))
    make_tx(db, amount=-15000, cat_id=cat_id, date_=date(2025, 8, 2))

    result = get_daily_heatmap(db)
    by_date = {e["date"]: e["total_paise"] for e in result["days"]}
    assert by_date.get("2025-08-01", 0) == 30000
    assert by_date.get("2025-08-02", 0) == 15000


# ── no-spend streak ───────────────────────────────────────────────────────────

def test_no_spend_streak_empty(db: Session):
    result = get_no_spend_streak(db)
    assert result["current_streak"] == 0
    assert result["longest_streak"] == 0


def test_no_spend_streak_calendar_structure(db: Session):
    cat = db.query(Category).filter(Category.slug == "dining_restaurants").first()
    if cat:
        make_tx(db, amount=-10000, cat_id=cat.id, date_=date(2025, 9, 1))
        result = get_no_spend_streak(db)
        assert "calendar" in result
        assert "current_streak" in result
        assert isinstance(result["calendar"], list)


# ── roundup savings ───────────────────────────────────────────────────────────

def test_roundup_savings_empty(db: Session):
    result = get_roundup_savings(db, unit=50)
    assert result["total_hypothetical_paise"] == 0
    assert result["disclaimer"] != ""


def test_roundup_savings_exact_multiple(db: Session):
    cat_id = get_any_expense_cat_id(db)
    make_tx(db, amount=-5000, cat_id=cat_id, date_=date(2025, 10, 1))  # exactly ₹50
    result = get_roundup_savings(db, unit=50)
    assert result["total_hypothetical_paise"] == 0


def test_roundup_savings_partial(db: Session):
    cat_id = get_any_expense_cat_id(db)
    make_tx(db, amount=-7300, cat_id=cat_id, date_=date(2025, 10, 5))  # ₹73
    result = get_roundup_savings(db, unit=100)
    assert result["total_hypothetical_paise"] == 2700  # ₹27 roundup


def test_roundup_savings_monthly_breakdown(db: Session):
    cat_id = get_any_expense_cat_id(db)
    make_tx(db, amount=-7300, cat_id=cat_id, date_=date(2025, 10, 5))
    make_tx(db, amount=-7300, cat_id=cat_id, date_=date(2025, 11, 5))
    result = get_roundup_savings(db, unit=100)
    assert len(result["monthly"]) == 2


# ── mood spend ────────────────────────────────────────────────────────────────

def test_mood_spend_all_tags_present(db: Session):
    result = get_mood_spend(db)
    moods = {e["mood"] for e in result["by_mood"]}
    assert {"happy", "stressed", "bored", "necessary", "regret"} == moods


def test_mood_spend_counts(db: Session):
    cat_id = get_any_expense_cat_id(db)
    make_tx(db, amount=-10000, cat_id=cat_id, mood=MoodTag.happy, date_=date(2025, 11, 1))
    make_tx(db, amount=-20000, cat_id=cat_id, mood=MoodTag.happy, date_=date(2025, 11, 2))
    make_tx(db, amount=-15000, cat_id=cat_id, mood=MoodTag.regret, date_=date(2025, 11, 3))

    result = get_mood_spend(db)
    by_mood = {e["mood"]: e for e in result["by_mood"]}
    assert by_mood["happy"]["count"] == 2
    assert by_mood["happy"]["total_paise"] == 30000
    assert by_mood["happy"]["average_paise"] == 15000
    assert by_mood["regret"]["count"] == 1


# ── API smoke tests ───────────────────────────────────────────────────────────

def test_api_restaurants():
    r = client.get("/api/v1/insights/restaurants")
    assert r.status_code == 200
    data = r.json()
    assert "restaurants" in data
    assert "total_orders" in data


def test_api_lifestyle_creep():
    r = client.get("/api/v1/insights/lifestyle-creep")
    assert r.status_code == 200
    data = r.json()
    assert "creep_detected" in data
    assert "months" in data
    assert "monthly_expense_growth_rate" in data


def test_api_seasonal_spikes():
    r = client.get("/api/v1/insights/seasonal-spikes")
    assert r.status_code == 200
    assert "spikes" in r.json()


def test_api_heatmap():
    r = client.get("/api/v1/insights/heatmap")
    assert r.status_code == 200
    assert "days" in r.json()


def test_api_timing():
    r = client.get("/api/v1/insights/timing")
    assert r.status_code == 200
    data = r.json()
    assert "by_day_of_week" in data
    assert len(data["by_day_of_week"]) == 7


def test_api_histogram():
    r = client.get("/api/v1/insights/histogram")
    assert r.status_code == 200
    assert "buckets" in r.json()


def test_api_no_spend_streak():
    r = client.get("/api/v1/insights/no-spend-streak")
    assert r.status_code == 200
    data = r.json()
    assert "current_streak" in data
    assert "longest_streak" in data


def test_api_roundup_savings():
    r = client.get("/api/v1/insights/roundup-savings?unit=50")
    assert r.status_code == 200
    data = r.json()
    assert "total_hypothetical_paise" in data
    assert data["disclaimer"] != ""


def test_api_mood_spend():
    r = client.get("/api/v1/insights/mood-spend")
    assert r.status_code == 200
    assert "by_mood" in r.json()


def test_api_cost_per_meal():
    r = client.get("/api/v1/insights/cost-per-meal")
    assert r.status_code == 200
    data = r.json()
    assert "avg_delivery_order_paise" in data
    assert "home_meal_cost_paise" in data
