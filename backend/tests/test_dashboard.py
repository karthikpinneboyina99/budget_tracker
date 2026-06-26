"""Tests for dashboard summary and trends endpoints."""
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

TEST_DB_URL = "sqlite:///./storage/test_dashboard.db"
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
        stored_path="./test.csv", processing_status="done"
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


def _add_tx(amount: int, date_str: str, currency: str = "INR", cat_slug: str | None = None):
    db = TestSession()
    cat_id = None
    if cat_slug:
        cat = db.query(Category).filter(Category.slug == cat_slug).first()
        cat_id = cat.id if cat else None
    db.add(Transaction(
        document_id=1,
        date=date.fromisoformat(date_str),
        description="test",
        amount=amount,
        currency=currency,
        category_id=cat_id,
    ))
    db.commit()
    db.close()


def test_summary_empty_period(client):
    res = client.get("/api/v1/dashboard/summary?period=2025-01")
    assert res.status_code == 200
    body = res.json()
    assert body["total_income_paise"] == 0
    assert body["total_expenses_paise"] == 0
    assert body["transaction_count"] == 0
    assert body["by_category"] == []


def test_summary_income_and_expense(client):
    _add_tx(8500000, "2025-06-01", cat_slug="income")      # ₹85,000 income
    _add_tx(-64900, "2025-06-02", cat_slug="online_food_delivery")   # -₹649
    _add_tx(-45000, "2025-06-10", cat_slug="groceries")    # -₹450

    res = client.get("/api/v1/dashboard/summary?period=2025-06")
    assert res.status_code == 200
    body = res.json()
    assert body["total_income_paise"] == 8500000
    assert body["total_expenses_paise"] == -64900 + -45000
    assert body["net_paise"] == 8500000 + (-64900 + -45000)
    assert body["savings_rate"] is not None
    assert body["transaction_count"] == 3
    slugs = {c["category_slug"] for c in body["by_category"]}
    assert "income" in slugs
    assert "groceries" in slugs


def test_summary_excludes_foreign_no_inr(client):
    _add_tx(8500000, "2025-06-01", cat_slug="income")
    # Foreign currency with no amount_inr — should be excluded
    db = TestSession()
    db.add(Transaction(
        document_id=1, date=date(2025, 6, 5),
        description="Hotel abroad", amount=-500000, currency="USD",
        amount_inr=None,
    ))
    db.commit()
    db.close()

    res = client.get("/api/v1/dashboard/summary?period=2025-06")
    body = res.json()
    # Only the INR income should count
    assert body["total_income_paise"] == 8500000
    assert body["total_expenses_paise"] == 0


def test_trends_empty(client):
    res = client.get("/api/v1/dashboard/trends?months=6")
    assert res.status_code == 200
    body = res.json()
    assert body["months"] == []
    assert body["by_category"] == []


def test_trends_multiple_months(client):
    _add_tx(8500000, "2025-04-01")
    _add_tx(-64900, "2025-04-15")
    _add_tx(8500000, "2025-05-01")
    _add_tx(-189250, "2025-05-20")

    res = client.get("/api/v1/dashboard/trends?months=6")
    assert res.status_code == 200
    body = res.json()
    periods = [m["period"] for m in body["months"]]
    assert "2025-04" in periods
    assert "2025-05" in periods
    assert len(body["months"]) == 2


def test_trends_savings_rate(client):
    _add_tx(10000000, "2025-06-01")   # ₹100k income
    _add_tx(-2000000, "2025-06-15")   # ₹20k expense → 80% savings rate

    res = client.get("/api/v1/dashboard/trends?months=6")
    month = next(m for m in res.json()["months"] if m["period"] == "2025-06")
    assert abs(month["savings_rate"] - 0.8) < 0.01


def test_summary_default_period_returns(client):
    # Default period should be current month — just check it returns 200
    res = client.get("/api/v1/dashboard/summary")
    assert res.status_code == 200
    assert "period" in res.json()
