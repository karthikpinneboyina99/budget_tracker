"""Tests for recurring detection and group CRUD."""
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
from app.services.recurring_detector import _normalize, detect_and_save

TEST_DB_URL = "sqlite:///./storage/test_recurring.db"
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


def _add_tx(description: str, amount: int, tx_date: str):
    db = TestSession()
    db.add(Transaction(
        document_id=1, date=date.fromisoformat(tx_date),
        description=description, amount=-abs(amount), currency="INR",
    ))
    db.commit()
    db.close()


# ── normalization ─────────────────────────────────────────────────────────────

def test_normalize_strips_upi():
    assert "netflix" in _normalize("UPI-NETFLIX.COM@axl")

def test_normalize_strips_digits():
    result = _normalize("HDFC CC PAYMENT 123456789")
    assert "123456789" not in result

def test_normalize_lowercase():
    assert _normalize("Swiggy") == _normalize("SWIGGY")


# ── detection (heuristic only, no LLM) ───────────────────────────────────────

def test_detect_creates_group(client):
    # 3 monthly Netflix payments spanning > 14 days
    _add_tx("NETFLIX.COM", 64900, "2025-03-15")
    _add_tx("NETFLIX.COM", 64900, "2025-04-15")
    _add_tx("NETFLIX.COM", 64900, "2025-05-15")

    res = client.post("/api/v1/recurring/detect?use_llm=false")
    assert res.status_code == 202

    # Run synchronously for test
    db = TestSession()
    count = detect_and_save(db, use_llm=False)
    db.close()
    assert count >= 1


def test_single_occurrence_not_grouped():
    db = TestSession()
    _add_tx("AMAZON PRIME", 179000, "2025-05-10")
    count = detect_and_save(db, use_llm=False)
    db.close()
    assert count == 0


def test_span_too_short_not_grouped():
    # 3 occurrences but all within 5 days
    _add_tx("Hotstar", 29900, "2025-05-10")
    _add_tx("Hotstar", 29900, "2025-05-11")
    _add_tx("Hotstar", 29900, "2025-05-12")
    db = TestSession()
    count = detect_and_save(db, use_llm=False)
    db.close()
    assert count == 0


def test_detect_marks_transactions():
    _add_tx("NETFLIX.COM", 64900, "2025-03-15")
    _add_tx("NETFLIX.COM", 64900, "2025-04-15")
    _add_tx("NETFLIX.COM", 64900, "2025-05-15")

    db = TestSession()
    detect_and_save(db, use_llm=False)
    txs = db.query(Transaction).filter(Transaction.is_recurring == True).all()
    db.close()
    assert len(txs) == 3
    assert all(t.recurring_group_id is not None for t in txs)


def test_idempotent_detect():
    _add_tx("NETFLIX.COM", 64900, "2025-03-15")
    _add_tx("NETFLIX.COM", 64900, "2025-04-15")
    _add_tx("NETFLIX.COM", 64900, "2025-05-15")
    db = TestSession()
    detect_and_save(db, use_llm=False)
    # Running again should not create duplicate groups
    count_before = db.query(__import__("app.models.recurring", fromlist=["RecurringGroup"]).RecurringGroup).count()
    detect_and_save(db, use_llm=False)
    count_after = db.query(__import__("app.models.recurring", fromlist=["RecurringGroup"]).RecurringGroup).count()
    db.close()
    assert count_before == count_after


# ── REST endpoints ─────────────────────────────────────────────────────────────

def test_list_groups_empty(client):
    res = client.get("/api/v1/recurring/groups")
    assert res.status_code == 200
    assert res.json() == []


def test_list_groups_after_detect(client):
    _add_tx("NETFLIX.COM", 64900, "2025-03-15")
    _add_tx("NETFLIX.COM", 64900, "2025-04-15")
    _add_tx("NETFLIX.COM", 64900, "2025-05-15")

    db = TestSession()
    detect_and_save(db, use_llm=False)
    db.close()

    res = client.get("/api/v1/recurring/groups")
    assert res.status_code == 200
    groups = res.json()
    assert len(groups) >= 1
    g = groups[0]
    assert g["transaction_count"] == 3
    assert len(g["recent_transactions"]) <= 5
    assert g["frequency"] == "monthly"


def test_update_group_label(client):
    _add_tx("NETFLIX.COM", 64900, "2025-03-15")
    _add_tx("NETFLIX.COM", 64900, "2025-04-15")
    _add_tx("NETFLIX.COM", 64900, "2025-05-15")
    db = TestSession()
    detect_and_save(db, use_llm=False)
    db.close()

    groups = client.get("/api/v1/recurring/groups").json()
    gid = groups[0]["id"]

    res = client.patch(f"/api/v1/recurring/groups/{gid}", json={"label": "Netflix", "status": "active"})
    assert res.status_code == 200
    assert res.json()["label"] == "Netflix"


def test_update_group_invalid_status(client):
    _add_tx("NETFLIX.COM", 64900, "2025-03-15")
    _add_tx("NETFLIX.COM", 64900, "2025-04-15")
    _add_tx("NETFLIX.COM", 64900, "2025-05-15")
    db = TestSession()
    detect_and_save(db, use_llm=False)
    db.close()
    groups = client.get("/api/v1/recurring/groups").json()
    gid = groups[0]["id"]
    res = client.patch(f"/api/v1/recurring/groups/{gid}", json={"status": "banana"})
    assert res.status_code == 422


def test_delete_group_unmarks_transactions(client):
    _add_tx("NETFLIX.COM", 64900, "2025-03-15")
    _add_tx("NETFLIX.COM", 64900, "2025-04-15")
    _add_tx("NETFLIX.COM", 64900, "2025-05-15")
    db = TestSession()
    detect_and_save(db, use_llm=False)
    db.close()

    groups = client.get("/api/v1/recurring/groups").json()
    gid = groups[0]["id"]

    res = client.delete(f"/api/v1/recurring/groups/{gid}")
    assert res.status_code == 204

    db = TestSession()
    still_marked = db.query(Transaction).filter(Transaction.is_recurring == True).count()
    db.close()
    assert still_marked == 0
