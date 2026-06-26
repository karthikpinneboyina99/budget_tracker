import pytest
from app.utils.json_repair import repair_and_parse


def test_plain_json_array():
    result = repair_and_parse('[{"amount": -100, "description": "Swiggy"}]')
    assert isinstance(result, list)
    assert result[0]["amount"] == -100


def test_strips_json_fences():
    raw = '```json\n[{"date": "2025-06-01", "amount": -500}]\n```'
    result = repair_and_parse(raw)
    assert isinstance(result, list)
    assert result[0]["amount"] == -500


def test_strips_plain_fences():
    raw = '```\n{"key": "value"}\n```'
    result = repair_and_parse(raw)
    assert result["key"] == "value"


def test_json_object():
    result = repair_and_parse('{"status": "ok", "count": 3}')
    assert result["count"] == 3


def test_text_before_json():
    raw = 'Here is the JSON:\n[{"amount": -200}]'
    result = repair_and_parse(raw)
    assert result[0]["amount"] == -200


def test_no_json_raises():
    with pytest.raises(ValueError, match="No JSON"):
        repair_and_parse("no json here at all")


def test_unmatched_bracket_raises():
    with pytest.raises(ValueError):
        repair_and_parse("[{broken")
