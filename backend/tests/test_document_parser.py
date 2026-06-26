"""Tests for document_parser validation logic — no real files, no LLM."""
import pytest
from app.services.document_parser import _validate_extraction, ExtractedItem


def test_validate_good_items():
    raw = [
        {"date": "2025-06-01", "description": "Swiggy", "amount": -450.0, "currency": "INR"},
        {"date": "2025-06-15", "description": "Salary", "amount": 50000.0, "currency": "INR"},
    ]
    items = _validate_extraction(raw)
    assert len(items) == 2
    assert items[0].description == "Swiggy"
    assert items[0].amount == -450.0


def test_validate_filters_zero_amount():
    raw = [
        {"date": "2025-06-01", "description": "Something", "amount": 0.0, "currency": "INR"},
    ]
    items = _validate_extraction(raw)
    assert len(items) == 0


def test_validate_filters_empty_description():
    raw = [{"date": "2025-06-01", "description": "", "amount": -100.0, "currency": "INR"}]
    items = _validate_extraction(raw)
    assert len(items) == 0


def test_validate_normalizes_currency():
    raw = [{"date": "2025-06-01", "description": "Hotel", "amount": -5000.0, "currency": "inr"}]
    items = _validate_extraction(raw)
    assert items[0].currency == "INR"


def test_validate_handles_garbage_gracefully():
    raw = [{"totally": "wrong"}, None, 42, "string"]
    items = _validate_extraction(raw)
    assert isinstance(items, list)


def test_validate_optional_fields():
    raw = [{"description": "Netflix", "amount": -649.0}]
    items = _validate_extraction(raw)
    assert len(items) == 1
    assert items[0].date is None
    assert items[0].time is None
    assert items[0].merchant_detail is None
    assert items[0].currency == "INR"
