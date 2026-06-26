"""Tests for budget goals CRUD, rollover math, and threshold status."""
import pytest
from datetime import date
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models.document import Document
from app.models.transaction import Transaction
from app.models.category import Category
from app.services.category_seeder import seed_categories

TEST_DB_URL = "sqlite:///./storage/test_budget.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSession = sessionmaker(bind=engine)


def override_get_db():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_db():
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
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _cat_id(slug: str) -> int:
    db = TestSession()
    cat = db.query(Category).filter(Category.slug == slug).first()
    db.close()
    return cat.id


def _add_expense(amount: int, period_date: str, slug: str):
    db = TestSession()
    cat = db.query(Category).filter(Category.slug == slug).first()
    db.add(Transaction(
        document_id=1,
        date=date.fromisoformat(period_date),
        description="test expense",
        amount=-amount,
        currency="INR",
        category_id=cat.id if cat else None,
    ))
    db.commit()
    db.close()


# ── CRUD ─────────────────────────────────────────────────────────────────────

def test_create_budget_goal(client):
    cat_id = _cat_id("groceries")
    res = client.post("/api/v1/budget/goals", json={
        "category_id": cat_id,
        "period": "2025-06",
        "base_amount": 1000000,    # ₹10,000
    })
    assert res.status_code == 201
    body = res.json()
    assert body["base_amount"] == 1000000
    assert body["rollover_in"] == 0
    assert body["effective_amount"] == 1000000
    assert body["category_slug"] == "groceries"


def test_create_goal_invalid_period(client):
    res = client.post("/api/v1/budget/goals", json={
        "category_id": 1,
        "period": "2025/06",
        "base_amount": 500000,
    })
    assert res.status_code == 422


def test_create_goal_upserts(client):
    cat_id = _cat_id("groceries")
    payload = {"category_id": cat_id, "period": "2025-06", "base_amount": 500000}
    client.post("/api/v1/budget/goals", json=payload)
    # upsert with higher amount
    payload["base_amount"] = 800000
    res = client.post("/api/v1/budget/goals", json=payload)
    assert res.status_code == 201
    assert res.json()["base_amount"] == 800000

    # still only one goal in list
    goals = client.get("/api/v1/budget/goals?period=2025-06").json()
    assert len(goals) == 1


def test_list_goals_empty(client):
    res = client.get("/api/v1/budget/goals?period=2020-01")
    assert res.status_code == 200
    assert res.json() == []


def test_update_goal(client):
    cat_id = _cat_id("dining_restaurants")
    res = client.post("/api/v1/budget/goals", json={
        "category_id": cat_id,
        "period": "2025-06",
        "base_amount": 500000,
    })
    goal_id = res.json()["id"]
    patch = client.patch(f"/api/v1/budget/goals/{goal_id}", json={"warning_threshold_pct": 70})
    assert patch.status_code == 200
    assert patch.json()["warning_threshold_pct"] == 70


def test_delete_goal(client):
    cat_id = _cat_id("travel")
    res = client.post("/api/v1/budget/goals", json={
        "category_id": cat_id, "period": "2025-06", "base_amount": 200000,
    })
    goal_id = res.json()["id"]
    del_res = client.delete(f"/api/v1/budget/goals/{goal_id}")
    assert del_res.status_code == 204
    assert client.get("/api/v1/budget/goals?period=2025-06").json() == []


# ── actual spend & status ─────────────────────────────────────────────────────

def test_goal_actual_spend_and_status(client):
    cat_id = _cat_id("groceries")
    client.post("/api/v1/budget/goals", json={
        "category_id": cat_id, "period": "2025-06", "base_amount": 500000,  # ₹5000
    })
    # Spend ₹4500 (90% of budget) → warning
    _add_expense(450000, "2025-06-10", "groceries")

    goals = client.get("/api/v1/budget/goals?period=2025-06").json()
    assert len(goals) == 1
    g = goals[0]
    assert g["actual_spend_paise"] == 450000
    assert g["pct_used"] == 90.0
    assert g["status"] == "warning"


def test_goal_status_over(client):
    cat_id = _cat_id("dining_restaurants")
    client.post("/api/v1/budget/goals", json={
        "category_id": cat_id, "period": "2025-06", "base_amount": 300000,  # ₹3000
    })
    _add_expense(400000, "2025-06-15", "dining_restaurants")   # ₹4000 > budget

    goals = client.get("/api/v1/budget/goals?period=2025-06").json()
    g = goals[0]
    assert g["status"] == "over"
    assert g["pct_used"] > 100


def test_goal_status_ok(client):
    cat_id = _cat_id("groceries")
    client.post("/api/v1/budget/goals", json={
        "category_id": cat_id, "period": "2025-06", "base_amount": 1000000,  # ₹10000
    })
    _add_expense(200000, "2025-06-05", "groceries")   # ₹2000 (20%)

    goals = client.get("/api/v1/budget/goals?period=2025-06").json()
    assert goals[0]["status"] == "ok"
    assert goals[0]["pct_used"] == 20.0


# ── rollover ──────────────────────────────────────────────────────────────────

def test_rollover_basic(client):
    cat_id = _cat_id("groceries")
    client.post("/api/v1/budget/goals", json={
        "category_id": cat_id, "period": "2025-06", "base_amount": 1000000,
    })
    # Spent ₹6000, leftover ₹4000 → rollover = min(4000*100, 1000000 * 1.0) = 400000 paise
    _add_expense(600000, "2025-06-10", "groceries")

    res = client.post("/api/v1/budget/rollover?from_period=2025-06&to_period=2025-07")
    assert res.status_code == 200
    assert res.json()["rolled_over_goals"] == 1

    goals = client.get("/api/v1/budget/goals?period=2025-07").json()
    assert len(goals) == 1
    g = goals[0]
    assert g["rollover_in"] == 400000
    assert g["effective_amount"] == 1000000 + 400000


def test_rollover_capped(client):
    cat_id = _cat_id("groceries")
    client.post("/api/v1/budget/goals", json={
        "category_id": cat_id, "period": "2025-06", "base_amount": 500000,  # ₹5000
    })
    # Spend nothing → leftover = 500000, cap = 500000 * 1.0 = 500000
    res = client.post("/api/v1/budget/rollover?from_period=2025-06&to_period=2025-07")
    assert res.status_code == 200

    goals = client.get("/api/v1/budget/goals?period=2025-07").json()
    g = goals[0]
    assert g["rollover_in"] == 500000   # exactly capped at base_amount
    assert g["effective_amount"] == 1000000


def test_rollover_no_leftover_skipped(client):
    cat_id = _cat_id("groceries")
    client.post("/api/v1/budget/goals", json={
        "category_id": cat_id, "period": "2025-06", "base_amount": 500000,
    })
    # Spend more than budget → no rollover
    _add_expense(600000, "2025-06-10", "groceries")
    res = client.post("/api/v1/budget/rollover?from_period=2025-06&to_period=2025-07")
    assert res.json()["rolled_over_goals"] == 0
    assert client.get("/api/v1/budget/goals?period=2025-07").json() == []
