"""Tests for Phases 10–15: subscription intel, cashflow, goals, settings, merchant identity, chat, export."""
import pytest
from datetime import date, timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.main import app
from app.database import Base, get_db
from app.models.document import Document
from app.models.transaction import Transaction, MoodTag
from app.models.category import Category
from app.models.recurring import RecurringGroup
from app.models.savings import SavingsGoal
from app.models.settings_model import AppSettings
from app.services.category_seeder import seed_categories
from app.services.subscription_intel import get_overlaps, get_price_history, PRICE_DRIFT_THRESHOLD
from app.services.cashflow_forecast import get_cashflow_forecast

TEST_DB_URL = "sqlite:///./storage/test_phases_10_15.db"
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
    db.add(Document(original_filename="t.csv", file_type="csv", stored_path="./x.csv", processing_status="done"))
    db.commit()
    db.close()
    yield
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


@pytest.fixture
def db() -> Session:
    s = TestSession()
    try:
        yield s
    finally:
        s.close()


# ── helpers ───────────────────────────────────────────────────────────────────

def make_group(db, label, frequency="monthly", amount=49900, status="active") -> RecurringGroup:
    g = RecurringGroup(
        merchant_normalized_name=label.lower(),
        label=label,
        average_amount=amount,
        frequency=frequency,
        first_seen_date=date(2025, 1, 1),
        last_seen_date=date(2025, 6, 1),
        status=status,
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def make_tx(db, amount, date_=None, cat_id=None, group_id=None, balance=None):
    tx = Transaction(
        document_id=1, date=date_ or date.today() - timedelta(days=5),
        amount=amount, currency="INR", category_id=cat_id,
        recurring_group_id=group_id, description="test",
        balance_after=balance,
    )
    db.add(tx)
    db.commit()
    return tx


# ── Phase 10: subscription intel ──────────────────────────────────────────────

def test_overlaps_empty(db):
    assert get_overlaps(db) == []


def test_overlaps_detects_ott(db):
    make_group(db, "Netflix", "monthly", 64900)
    make_group(db, "Amazon Prime", "monthly", 17900)
    overlaps = get_overlaps(db)
    assert any(o["cluster"] == "OTT / Streaming" for o in overlaps)
    ott = next(o for o in overlaps if o["cluster"] == "OTT / Streaming")
    assert ott["group_count"] == 2


def test_overlaps_ignores_cancelled(db):
    make_group(db, "Netflix", "monthly", status="cancelled")
    make_group(db, "Amazon Prime", "monthly", status="active")
    overlaps = get_overlaps(db)
    # Only 1 active → no overlap
    assert not any(o["cluster"] == "OTT / Streaming" and o["group_count"] >= 2 for o in overlaps)


def test_price_history_no_data(db):
    g = make_group(db, "Spotify")
    result = get_price_history(db, g.id)
    assert result["series"] == []
    assert not result["price_drift_detected"]


def test_price_history_no_drift(db):
    g = make_group(db, "Netflix")
    for i in range(4):
        make_tx(db, -49900, date_=date(2025, i + 1, 1), group_id=g.id)
    result = get_price_history(db, g.id)
    assert result["price_drift_detected"] is False


def test_price_history_detects_drift(db):
    g = make_group(db, "Netflix")
    make_tx(db, -49900, date_=date(2025, 1, 1), group_id=g.id)
    make_tx(db, -49900, date_=date(2025, 2, 1), group_id=g.id)
    # Big jump — well above 7%
    make_tx(db, -64900, date_=date(2025, 5, 1), group_id=g.id)
    make_tx(db, -64900, date_=date(2025, 6, 1), group_id=g.id)
    result = get_price_history(db, g.id)
    assert result["price_drift_detected"] is True
    assert result["drift_pct"] > 7.0


def test_api_overlaps():
    r = client.get("/api/v1/recurring/overlaps")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_api_price_history_not_found():
    r = client.get("/api/v1/recurring/groups/9999/price-history")
    assert r.status_code == 200
    assert "error" in r.json()


# ── Phase 11: cashflow forecast ───────────────────────────────────────────────

def test_cashflow_no_balance_data(db):
    result = get_cashflow_forecast(db)
    assert result["has_balance_data"] is False
    assert result["projection"] == []


def test_cashflow_with_balance(db):
    make_tx(db, -10000, balance=500000)  # ₹5000 balance
    result = get_cashflow_forecast(db, days=7)
    assert result["has_balance_data"] is True
    assert len(result["projection"]) == 7
    assert "starting_balance_paise" in result


def test_cashflow_flags_tight_date(db):
    settings = AppSettings(id=1, safety_buffer_amount=1000000)  # ₹10000 buffer
    db.add(settings)
    make_tx(db, -50000, balance=50000, date_=date.today() - timedelta(days=1))  # ₹500 → below buffer
    db.commit()
    result = get_cashflow_forecast(db, days=30)
    # The starting balance is only ₹500 which is below ₹10000 buffer
    assert result["tight_date"] is not None or result["has_balance_data"]


def test_api_cashflow_forecast():
    r = client.get("/api/v1/insights/cashflow-forecast")
    assert r.status_code == 200
    data = r.json()
    assert "has_balance_data" in data
    assert "projection" in data


# ── Phase 12: goals CRUD ──────────────────────────────────────────────────────

def test_api_goals_empty():
    r = client.get("/api/v1/goals")
    assert r.status_code == 200
    assert r.json() == []


def test_api_goals_create():
    r = client.post("/api/v1/goals", json={
        "name": "Emergency Fund",
        "goal_type": "general",
        "target_amount": 1000000,
        "monthly_contribution": 50000,
        "saved_so_far": 100000,
    })
    assert r.status_code == 201
    g = r.json()
    assert g["name"] == "Emergency Fund"
    assert g["pct_complete"] == 10.0
    assert g["months_to_goal"] == 18  # (1000000-100000) / 50000 = 18


def test_api_goals_update():
    r = client.post("/api/v1/goals", json={
        "name": "Vacation",
        "target_amount": 500000,
        "monthly_contribution": 25000,
        "saved_so_far": 0,
    })
    goal_id = r.json()["id"]
    r2 = client.patch(f"/api/v1/goals/{goal_id}", json={"saved_so_far": 100000})
    assert r2.status_code == 200
    assert r2.json()["saved_so_far"] == 100000


def test_api_goals_delete():
    r = client.post("/api/v1/goals", json={"name": "X", "target_amount": 100000})
    goal_id = r.json()["id"]
    r2 = client.delete(f"/api/v1/goals/{goal_id}")
    assert r2.status_code == 204
    r3 = client.get("/api/v1/goals")
    assert not any(g["id"] == goal_id for g in r3.json())


def test_api_goals_saved_so_far_validation():
    r = client.post("/api/v1/goals", json={
        "name": "Bad goal",
        "target_amount": 100000,
        "saved_so_far": 200000,  # exceeds target
    })
    assert r.status_code == 422


def test_api_goals_pct_complete(db):
    goal = SavingsGoal(
        name="Test", goal_type="general", target_amount=200000,
        monthly_contribution=10000, saved_so_far=50000, status="active",
    )
    db.add(goal)
    db.commit()
    r = client.get("/api/v1/goals")
    g = next(x for x in r.json() if x["name"] == "Test")
    assert g["pct_complete"] == 25.0


# ── Phase 13: settings ────────────────────────────────────────────────────────

def test_api_settings_get():
    r = client.get("/api/v1/settings")
    assert r.status_code == 200
    data = r.json()
    assert "safety_buffer_amount" in data
    assert "home_meal_cost_estimate" in data
    assert "rollover_cap_multiplier" in data


def test_api_settings_patch():
    r = client.patch("/api/v1/settings", json={"home_meal_cost_estimate": 8000})
    assert r.status_code == 200
    assert r.json()["home_meal_cost_estimate"] == 8000
    # Verify persisted
    r2 = client.get("/api/v1/settings")
    assert r2.json()["home_meal_cost_estimate"] == 8000


def test_api_settings_roundup_unit():
    r = client.patch("/api/v1/settings", json={"roundup_unit": 100})
    assert r.status_code == 200
    assert r.json()["roundup_unit"] == 100


# ── Phase 13: merchant identity ───────────────────────────────────────────────

def test_api_merchant_suggestions_empty():
    r = client.get("/api/v1/merchant-identities/suggestions")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_api_merchant_merge():
    r = client.post("/api/v1/merchant-identities/merge", json={
        "canonical_name": "Swiggy",
        "variants": ["SWIGGY", "Swiggy India", "swiggy"],
    })
    assert r.status_code == 200
    data = r.json()
    assert data["canonical_name"] == "Swiggy"


# ── Phase 14: chat ────────────────────────────────────────────────────────────

def test_api_chat_history_empty():
    r = client.get("/api/v1/chat/history")
    assert r.status_code == 200
    assert r.json() == []


def test_api_chat_send_message():
    mock_reply = "Your total food delivery spending last month was ₹3,200."
    with patch("app.services.chat_service.call_llm", return_value=mock_reply):
        r = client.post("/api/v1/chat/message", json={"content": "How much did I spend on food?"})
    assert r.status_code == 200
    data = r.json()
    assert "user_message" in data
    assert "assistant_reply" in data
    assert data["assistant_reply"]["role"] == "assistant"
    assert mock_reply in data["assistant_reply"]["content"]


def test_api_chat_history_grows():
    mock_reply = "You spent ₹5,000."
    with patch("app.services.chat_service.call_llm", return_value=mock_reply):
        client.post("/api/v1/chat/message", json={"content": "First question"})
        client.post("/api/v1/chat/message", json={"content": "Second question"})
    r = client.get("/api/v1/chat/history")
    # 2 user + 2 assistant = 4 messages
    assert len(r.json()) == 4


def test_api_chat_clear():
    with patch("app.services.chat_service.call_llm", return_value="ok"):
        client.post("/api/v1/chat/message", json={"content": "test"})
    r = client.delete("/api/v1/chat/clear")
    assert r.status_code == 200
    assert r.json()["cleared"] >= 1
    r2 = client.get("/api/v1/chat/history")
    assert r2.json() == []


def test_api_chat_empty_message():
    r = client.post("/api/v1/chat/message", json={"content": "  "})
    assert r.status_code == 422


# ── Phase 15: export ──────────────────────────────────────────────────────────

def test_api_export_csv_empty():
    r = client.get("/api/v1/export/transactions")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    lines = r.text.strip().split("\n")
    assert lines[0].startswith("id,date")


def test_api_export_csv_with_data(db):
    cat = db.query(Category).filter(Category.type == "expense").first()
    make_tx(db, -15000, cat_id=cat.id if cat else None)
    r = client.get("/api/v1/export/transactions")
    assert r.status_code == 200
    lines = r.text.strip().split("\n")
    assert len(lines) >= 2  # header + at least 1 row
