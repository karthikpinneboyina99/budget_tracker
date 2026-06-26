import json
import re
import logging

logger = logging.getLogger(__name__)


def repair_and_parse(raw: str) -> dict | list:
    """Strip markdown fences and extract the first valid JSON object or array."""
    text = re.sub(r"```(?:json)?", "", raw).strip()
    text = text.rstrip("`").strip()

    start_obj = text.find("{")
    start_arr = text.find("[")

    if start_obj == -1 and start_arr == -1:
        raise ValueError(f"No JSON found in LLM response: {raw[:200]!r}")

    if start_arr != -1 and (start_obj == -1 or start_arr < start_obj):
        start = start_arr
        end_char = "]"
    else:
        start = start_obj
        end_char = "}"

    end = text.rfind(end_char)
    if end == -1:
        raise ValueError("Unmatched JSON brackets in LLM response")

    candidate = text[start : end + 1]
    try:
        return json.loads(candidate)
    except json.JSONDecodeError as exc:
        logger.warning(f"JSON parse failed after fence strip: {exc}")
        raise ValueError(f"Could not parse JSON from LLM response: {exc}") from exc
