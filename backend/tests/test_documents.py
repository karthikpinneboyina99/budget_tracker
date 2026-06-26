import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models.document import Document
from app.services.category_seeder import seed_categories

TEST_DB_URL = "sqlite:///./storage/test_docs.db"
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


def _make_doc(status="done") -> Document:
    return Document(
        original_filename="test.pdf",
        file_type="pdf",
        stored_path="./storage/uploads/test.pdf",
        processing_status=status,
    )


def test_list_documents_empty(client):
    res = client.get("/api/v1/documents")
    assert res.status_code == 200
    assert res.json() == {"items": [], "total": 0}


def test_list_documents(client):
    db = TestSession()
    db.add(_make_doc())
    db.commit()
    db.close()

    res = client.get("/api/v1/documents")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0]["original_filename"] == "test.pdf"


def test_get_document(client):
    db = TestSession()
    doc = _make_doc()
    db.add(doc)
    db.commit()
    doc_id = doc.id
    db.close()

    res = client.get(f"/api/v1/documents/{doc_id}")
    assert res.status_code == 200
    assert res.json()["id"] == doc_id


def test_get_document_not_found(client):
    res = client.get("/api/v1/documents/9999")
    assert res.status_code == 404


def test_delete_document(client):
    db = TestSession()
    doc = _make_doc("done")
    db.add(doc)
    db.commit()
    doc_id = doc.id
    db.close()

    res = client.delete(f"/api/v1/documents/{doc_id}")
    assert res.status_code == 204

    res = client.get(f"/api/v1/documents/{doc_id}")
    assert res.status_code == 404


def test_delete_processing_document_rejected(client):
    db = TestSession()
    doc = _make_doc("processing")
    db.add(doc)
    db.commit()
    doc_id = doc.id
    db.close()

    res = client.delete(f"/api/v1/documents/{doc_id}")
    assert res.status_code == 409


def test_retry_failed_document(client):
    db = TestSession()
    doc = _make_doc("failed")
    doc.error_message = "parsing error"
    db.add(doc)
    db.commit()
    doc_id = doc.id
    db.close()

    res = client.post(f"/api/v1/documents/{doc_id}/retry")
    assert res.status_code == 200
    body = res.json()
    assert body["processing_status"] == "pending"
    assert body["error_message"] is None


def test_retry_done_document_rejected(client):
    db = TestSession()
    doc = _make_doc("done")
    db.add(doc)
    db.commit()
    doc_id = doc.id
    db.close()

    res = client.post(f"/api/v1/documents/{doc_id}/retry")
    assert res.status_code == 409
