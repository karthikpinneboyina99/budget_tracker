import pytest
from datetime import date
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models.document import Document
from app.models.transaction import Transaction, MoodTag
from app.services.category_seeder import seed_categories

TEST_DB_URL = "sqlite:///./storage/test_txns.db"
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
        original_filename="bank.pdf",
        file_type="pdf",
        stored_path="./storage/uploads/bank.pdf",
        processing_status="done",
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


def _add_tx(amount=-50000, description="Swiggy", currency="INR"):
    db = TestSession()
    db.add(Transaction(
        document_id=1,
        date=date(2025, 6, 1),
        description=description,
        amount=amount,
        currency=currency,
    ))
    db.commit()
    db.close()


def test_list_transactions_empty(client):
    res = client.get("/api/v1/transactions")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 0
    assert body["items"] == []


def test_list_transactions(client):
    _add_tx()
    res = client.get("/api/v1/transactions")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0]["description"] == "Swiggy"
    assert body["items"][0]["amount"] == -50000


def test_get_transaction(client):
    _add_tx()
    tx_id = TestSession().query(Transaction).first().id
    res = client.get(f"/api/v1/transactions/{tx_id}")
    assert res.status_code == 200
    assert res.json()["id"] == tx_id


def test_get_transaction_not_found(client):
    res = client.get("/api/v1/transactions/9999")
    assert res.status_code == 404


def test_update_transaction_category(client):
    _add_tx()
    db = TestSession()
    tx_id = db.query(Transaction).first().id
    # Get groceries category id
    from app.models.category import Category
    cat = db.query(Category).filter(Category.slug == "groceries").first()
    cat_id = cat.id
    db.close()

    res = client.patch(f"/api/v1/transactions/{tx_id}", json={"category_id": cat_id})
    assert res.status_code == 200
    body = res.json()
    assert body["category_id"] == cat_id
    assert body["category_slug"] == "groceries"
    assert body["category_short_label"] == "Groceries"


def test_update_transaction_mood_tag(client):
    _add_tx()
    tx_id = TestSession().query(Transaction).first().id
    res = client.patch(f"/api/v1/transactions/{tx_id}", json={"mood_tag": "stressed"})
    assert res.status_code == 200
    assert res.json()["mood_tag"] == "stressed"


def test_update_transaction_invalid_category(client):
    _add_tx()
    tx_id = TestSession().query(Transaction).first().id
    res = client.patch(f"/api/v1/transactions/{tx_id}", json={"category_id": 9999})
    assert res.status_code == 404


def test_delete_transaction(client):
    _add_tx()
    tx_id = TestSession().query(Transaction).first().id
    res = client.delete(f"/api/v1/transactions/{tx_id}")
    assert res.status_code == 204
    res = client.get(f"/api/v1/transactions/{tx_id}")
    assert res.status_code == 404


def test_filter_by_category_slug(client):
    _add_tx(description="Zomato")
    _add_tx(description="Salary", amount=500000)
    # assign category to first tx
    db = TestSession()
    from app.models.category import Category
    cat = db.query(Category).filter(Category.slug == "online_food_delivery").first()
    tx = db.query(Transaction).filter(Transaction.description == "Zomato").first()
    tx.category_id = cat.id
    db.commit()
    db.close()

    res = client.get("/api/v1/transactions?category_slug=online_food_delivery")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0]["description"] == "Zomato"


def test_foreign_currency_transaction(client):
    _add_tx(description="Amazon US", currency="USD")
    res = client.get("/api/v1/transactions?currency=USD")
    assert res.status_code == 200
    assert res.json()["total"] == 1
    assert res.json()["items"][0]["currency"] == "USD"


def test_search_by_description(client):
    _add_tx(description="Swiggy Food Order")
    _add_tx(description="HDFC Credit Card Bill")
    res = client.get("/api/v1/transactions?search=swiggy")
    assert res.status_code == 200
    assert res.json()["total"] == 1
    assert "Swiggy" in res.json()["items"][0]["description"]


def test_search_no_match(client):
    _add_tx(description="Zomato Order")
    res = client.get("/api/v1/transactions?search=amazon")
    assert res.status_code == 200
    assert res.json()["total"] == 0
