"""Tests for savings planner service and API endpoints (Phase 9)."""
import json
import pytest
from datetime import date
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.main import app
from app.database import Base, get_db
from app.models.document import Document
from app.models.transaction import Transaction
from app.models.category import Category
from app.models.savings import SavingsPlan
from app.services.category_seeder import seed_categories
from app.services.savings_planner import (
    _build_spending_summary, _build_recurring_summary, generate_plan, get_latest_plan,
)

TEST_DB_URL = "sqlite:///./storage/test_savings_plan.db"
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


def _recent_date(months_ago: int = 1) -> date:
    from datetime import datetime
    today = datetime.today()
    month = today.month - months_ago
    year = today.year + (month - 1) // 12
    month = ((month - 1) % 12) + 1
    return date(year, month, 10)


def make_tx(db: Session, *, amount: int, cat_id: int | None = None,
            date_: date | None = None):
    tx = Transaction(
        document_id=1, date=date_ or _recent_date(1), amount=amount,
        currency="INR", category_id=cat_id, description="Test tx",
    )
    db.add(tx)
    db.commit()
    return tx


def get_cat_id(db: Session, slug: str) -> int | None:
    c = db.query(Category).filter(Category.slug == slug).first()
    return c.id if c else None


# ── mock LLM response ─────────────────────────────────────────────────────────

MOCK_LLM_RESPONSE = json.dumps({
    "summary": "Your spending looks healthy overall. A few tweaks can save you ₹3,000/month.",
    "recommendations": [
        {
            "category": "Online Food Delivery (Swiggy, Zomato, etc.)",
            "action": "Cook 3 more meals at home per week",
            "rationale": "Food delivery averages ₹450/order — cooking saves ~₹300/meal",
            "estimated_monthly_savings": 3600,
        }
    ],
    "suggested_monthly_budget": [
        {
            "category": "Online Food Delivery (Swiggy, Zomato, etc.)",
            "current_spend": 8000,
            "suggested_budget": 5000,
        }
    ],
    "budget_recap": [
        {
            "category": "Online Food Delivery (Swiggy, Zomato, etc.)",
            "budgeted": 6000,
            "actual": 8000,
            "variance": -2000,
            "note": "Over budget by ₹2,000 — highest spend category",
        }
    ],
    "projected_total_monthly_savings": 3600,
    "closing_note": "Small consistent changes lead to big savings over time.",
})


# ── spending summary ──────────────────────────────────────────────────────────

def test_spending_summary_empty(db: Session):
    result = _build_spending_summary(db)
    assert result == []


def test_spending_summary_groups_by_category(db: Session):
    food_id = get_cat_id(db, "online_food_delivery")
    dining_id = get_cat_id(db, "dining_restaurants")
    make_tx(db, amount=-50000, cat_id=food_id, date_=_recent_date(2))
    make_tx(db, amount=-50000, cat_id=food_id, date_=_recent_date(1))
    make_tx(db, amount=-30000, cat_id=dining_id, date_=_recent_date(1))

    result = _build_spending_summary(db)
    names = [r["category"] for r in result]
    assert any("Food Delivery" in n or "Online Food" in n for n in names)
    assert all("monthly_avg_inr" in r for r in result)
    assert all("last_3m_total_inr" in r for r in result)


def test_spending_summary_excludes_income(db: Session):
    income_id = get_cat_id(db, "income")
    make_tx(db, amount=500000, cat_id=income_id, date_=_recent_date(1))
    result = _build_spending_summary(db)
    # Income transactions (positive) should not appear in spending summary
    assert all(r["last_3m_total_inr"] >= 0 for r in result)


# ── recurring summary ─────────────────────────────────────────────────────────

def test_recurring_summary_empty(db: Session):
    result = _build_recurring_summary(db)
    assert result == []


# ── plan generation ───────────────────────────────────────────────────────────

def test_generate_plan_stores_in_db(db: Session):
    food_id = get_cat_id(db, "online_food_delivery")
    make_tx(db, amount=-50000, cat_id=food_id, date_=_recent_date(1))

    with patch("app.services.savings_planner.call_llm_for_json", return_value=MOCK_LLM_RESPONSE):
        plan = generate_plan(db)

    assert plan.id is not None
    assert "healthy" in plan.summary_text.lower()
    assert len(plan.recommendations) == 1
    assert plan.recommendations[0]["estimated_monthly_savings_paise"] == 360000  # ₹3600 × 100
    assert plan.projected_total_monthly_savings == 360000
    assert plan.period_start is not None
    assert plan.period_end is not None


def test_generate_plan_paise_conversion(db: Session):
    food_id = get_cat_id(db, "online_food_delivery")
    make_tx(db, amount=-80000, cat_id=food_id, date_=_recent_date(1))

    with patch("app.services.savings_planner.call_llm_for_json", return_value=MOCK_LLM_RESPONSE):
        plan = generate_plan(db)

    # LLM returned 8000 INR current_spend → should be 800000 paise
    smb = plan.suggested_monthly_budget
    assert len(smb) == 1
    assert smb[0]["current_spend_paise"] == 800000
    assert smb[0]["suggested_budget_paise"] == 500000


def test_generate_plan_budget_recap(db: Session):
    with patch("app.services.savings_planner.call_llm_for_json", return_value=MOCK_LLM_RESPONSE):
        plan = generate_plan(db)

    assert len(plan.budget_recap) == 1
    recap = plan.budget_recap[0]
    assert recap["budgeted_paise"] == 600000
    assert recap["actual_paise"] == 800000
    assert recap["variance_paise"] == -200000


def test_get_latest_plan_none_when_empty(db: Session):
    result = get_latest_plan(db)
    assert result is None


def test_get_latest_plan_returns_newest(db: Session):
    with patch("app.services.savings_planner.call_llm_for_json", return_value=MOCK_LLM_RESPONSE):
        plan1 = generate_plan(db)
        plan2 = generate_plan(db)

    latest = get_latest_plan(db)
    assert latest.id == plan2.id


# ── API tests ─────────────────────────────────────────────────────────────────

def test_api_latest_no_plan():
    r = client.get("/api/v1/savings-plan/latest")
    assert r.status_code == 200
    assert r.json() is None


def test_api_generate_plan():
    with patch("app.services.savings_planner.call_llm_for_json", return_value=MOCK_LLM_RESPONSE):
        r = client.post("/api/v1/savings-plan/generate")
    assert r.status_code == 200
    data = r.json()
    assert "plan" in data
    plan = data["plan"]
    assert "summary_text" in plan
    assert "recommendations" in plan
    assert "projected_total_monthly_savings" in plan
    assert plan["projected_total_monthly_savings"] == 360000


def test_api_latest_returns_plan():
    with patch("app.services.savings_planner.call_llm_for_json", return_value=MOCK_LLM_RESPONSE):
        client.post("/api/v1/savings-plan/generate")
    r = client.get("/api/v1/savings-plan/latest")
    assert r.status_code == 200
    plan = r.json()
    assert plan is not None
    assert "summary_text" in plan


def test_api_history():
    with patch("app.services.savings_planner.call_llm_for_json", return_value=MOCK_LLM_RESPONSE):
        client.post("/api/v1/savings-plan/generate")
        client.post("/api/v1/savings-plan/generate")
    r = client.get("/api/v1/savings-plan/history")
    assert r.status_code == 200
    plans = r.json()
    assert len(plans) == 2


def test_api_generate_handles_llm_error():
    with patch("app.services.savings_planner.call_llm_for_json", side_effect=RuntimeError("rate limited")):
        r = client.post("/api/v1/savings-plan/generate")
    assert r.status_code == 502
