import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.services.category_seeder import seed_categories

TEST_DB_URL = "sqlite:///./storage/test_spendlens.db"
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
    db.close()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_list_categories(client):
    res = client.get("/api/v1/categories")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 17
    slugs = {c["slug"] for c in data}
    assert "groceries" in slugs
    assert "online_food_delivery" in slugs
    assert "income" in slugs


def test_category_has_required_fields(client):
    res = client.get("/api/v1/categories")
    cat = res.json()[0]
    assert "id" in cat
    assert "name" in cat
    assert "slug" in cat
    assert "short_label" in cat
    assert "type" in cat


def test_get_category_by_slug(client):
    res = client.get("/api/v1/categories/groceries")
    assert res.status_code == 200
    assert res.json()["name"] == "Groceries"


def test_get_category_not_found(client):
    res = client.get("/api/v1/categories/nonexistent")
    assert res.status_code == 404
