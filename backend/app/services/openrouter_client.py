import logging
import time
import httpx

from app.config import settings

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_AFTER_DEFAULT = 10


def _build_messages(prompt: str, images_b64: list[str] | None = None) -> list[dict]:
    if not images_b64:
        return [{"role": "user", "content": prompt}]
    # Multimodal: text + image(s)
    content: list[dict] = [{"type": "text", "text": prompt}]
    for b64 in images_b64:
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
        })
    return [{"role": "user", "content": content}]


def _call_once(model: str, messages: list[dict]) -> str:
    resp = httpx.post(
        f"{settings.openrouter_base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
        },
        json={"model": model, "messages": messages},
        timeout=120.0,
    )
    if resp.status_code in (503,) or (
        resp.status_code == 200 and "model_unavailable" in resp.text
    ):
        raise _ModelUnavailable(model)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"]


class _ModelUnavailable(Exception):
    pass


def call_llm(prompt: str, images_b64: list[str] | None = None) -> str:
    """
    Call OpenRouter with primary model, automatic fallback, and retry on 429.
    Returns raw response string from the model.
    """
    messages = _build_messages(prompt, images_b64)
    models = [settings.openrouter_model, settings.openrouter_fallback_model]

    for model_idx, model in enumerate(models):
        last_exc: Exception | None = None
        for attempt in range(MAX_RETRIES):
            try:
                result = _call_once(model, messages)
                if model_idx > 0:
                    logger.info(f"LLM fallback succeeded with {model!r}")
                return result
            except _ModelUnavailable:
                logger.warning(f"Model {model!r} unavailable, trying fallback")
                break  # try next model
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 429:
                    retry_after = int(exc.response.headers.get("Retry-After", RETRY_AFTER_DEFAULT))
                    logger.warning(f"Rate limited (attempt {attempt+1}/{MAX_RETRIES}); waiting {retry_after}s")
                    time.sleep(retry_after)
                    last_exc = exc
                else:
                    raise
            except Exception as exc:
                last_exc = exc
                wait = 2 ** attempt
                logger.warning(f"LLM call failed (attempt {attempt+1}/{MAX_RETRIES}): {exc}; retry in {wait}s")
                time.sleep(wait)
        if last_exc and model_idx == len(models) - 1:
            raise RuntimeError(f"All LLM attempts exhausted: {last_exc}") from last_exc

    raise RuntimeError("All models and retries exhausted")


def call_llm_for_json(prompt: str, images_b64: list[str] | None = None) -> str:
    """Call LLM and, if the first response isn't valid JSON, retry with a correction prompt."""
    import json
    from app.utils.json_repair import repair_and_parse

    raw = call_llm(prompt, images_b64)
    try:
        repair_and_parse(raw)
        return raw
    except ValueError:
        logger.warning("First LLM response not valid JSON — retrying with correction prompt")
        correction = (
            "The previous response was not valid JSON. "
            "Return ONLY the JSON array/object, no markdown fences, no commentary:\n\n"
            + prompt
        )
        return call_llm(correction, images_b64)
