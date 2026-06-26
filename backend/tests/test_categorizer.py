"""Tests for categorizer validation logic — no LLM calls."""
import pytest
from app.services.categorizer import _validate_categorization, CategorizationItem


def test_validate_good_items():
    raw = [
        {"id": 1, "category": "Groceries", "confidence": 0.95},
        {"id": 2, "category": "Income", "confidence": 0.88},
    ]
    items = _validate_categorization(raw)
    assert len(items) == 2
    assert items[0].id == 1
    assert items[0].category == "Groceries"
    assert items[0].confidence == 0.95


def test_validate_clamps_confidence_default():
    raw = [{"id": 1, "category": "Dining & Restaurants"}]
    items = _validate_categorization(raw)
    assert items[0].confidence == 0.5


def test_validate_handles_garbage():
    raw = ["not an object", None, 42]
    items = _validate_categorization(raw)
    assert items == []


def test_validate_empty():
    assert _validate_categorization([]) == []


def test_validate_ignores_extra_fields():
    raw = [{"id": 5, "category": "Travel", "confidence": 0.7, "extra_field": "ignored"}]
    items = _validate_categorization(raw)
    assert len(items) == 1
    assert items[0].id == 5
