"""Thin OpenAI-compatible client for the tutor's brain.

Both Isoquant and BlazeInfer speak the same `/chat/completions` shape, so the
provider lives entirely in configuration. Two entry points matter:

* `chat_json` — one short structured decision for the live coach. Latency is
  the product, so the caller sets a small `max_tokens` and the provider's
  reasoning pass is disabled with `reasoning_effort: "none"`.
* `vision_text` — an image in, text out, used for handwritten question/answer
  pages before extraction.

Nothing here retries. A coach call that misses its budget is better skipped
than spoken late; the deterministic ladder still covers the turn.
"""

from __future__ import annotations

import base64
import json
import logging
import re
from typing import Any

import httpx

from ..config import Settings, get_settings

logger = logging.getLogger(__name__)

_JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)


class LLMError(RuntimeError):
    """Raised when the configured provider cannot be used."""


def llm_available(settings: Settings | None = None) -> bool:
    return (settings or get_settings()).llm_ready


def _endpoint(settings: Settings) -> str:
    if not settings.llm_base_url:
        raise LLMError("LLM_BASE_URL is not configured.")
    return f"{settings.llm_base_url.rstrip('/')}/chat/completions"


def _headers(settings: Settings) -> dict[str, str]:
    if not settings.llm_api_key:
        raise LLMError("LLM_API_KEY is not configured.")
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    headers.update(settings.llm_headers_dict)
    return headers


def _payload(
    settings: Settings,
    *,
    model: str,
    messages: list[dict[str, Any]],
    max_tokens: int,
    temperature: float,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
        "store": False,
    }
    effort = (settings.llm_reasoning_effort or "").strip()
    if effort:
        # Without this the model can spend the whole budget on
        # `reasoning_content` and return `content: null`.
        payload["reasoning_effort"] = effort
    return payload


async def _post(settings: Settings, payload: dict[str, Any], timeout_s: float) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            response = await client.post(
                _endpoint(settings), json=payload, headers=_headers(settings)
            )
    except httpx.HTTPError as exc:
        raise LLMError(f"LLM request failed: {exc.__class__.__name__}") from exc

    if response.status_code >= 400:
        detail = response.text[:200].replace("\n", " ")
        raise LLMError(f"LLM returned {response.status_code}: {detail}")

    try:
        data = response.json()
    except ValueError as exc:
        raise LLMError("LLM returned a non-JSON body.") from exc
    return data


def _message_content(data: dict[str, Any]) -> str:
    choices = data.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        # Some compatible providers return content parts.
        parts = [
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and part.get("type") in {"text", "output_text"}
        ]
        return "".join(parts)
    return ""


def parse_json_object(text: str) -> dict[str, Any] | None:
    """Pull the first JSON object out of a model reply.

    Models wrap JSON in fences or add a sentence before it often enough that
    strict `json.loads` is the wrong contract for a live loop.
    """
    text = (text or "").strip()
    if not text:
        return None
    candidates = [text]
    fenced = re.findall(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidates.extend(part.strip() for part in fenced)
    match = _JSON_BLOCK.search(text)
    if match:
        candidates.append(match.group(0))
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


async def chat_json(
    system: str,
    user: str,
    *,
    max_tokens: int = 220,
    temperature: float = 0.2,
    timeout_s: float | None = None,
    settings: Settings | None = None,
) -> dict[str, Any] | None:
    """One structured reply, or None when the loop should keep listening."""
    settings = settings or get_settings()
    if not settings.llm_ready:
        return None
    payload = _payload(
        settings,
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        max_tokens=max_tokens,
        temperature=temperature,
    )
    budget = timeout_s if timeout_s is not None else settings.live_coach_timeout_s
    try:
        data = await _post(settings, payload, budget)
    except LLMError as exc:
        logger.warning("Live coach skipped: %s", exc)
        return None
    parsed = parse_json_object(_message_content(data))
    if parsed is None:
        logger.warning(
            "Live coach returned no JSON (finish=%s)",
            (data.get("choices") or [{}])[0].get("finish_reason"),
        )
    return parsed


async def vision_text(
    system: str,
    prompt: str,
    image_bytes: bytes,
    mime: str = "image/jpeg",
    *,
    max_tokens: int = 1600,
    timeout_s: float = 60.0,
    settings: Settings | None = None,
) -> str:
    """Read text from an image (handwriting or print) with the vision model."""
    settings = settings or get_settings()
    if not settings.llm_ready:
        raise LLMError("The LLM is not configured, so images cannot be read.")
    encoded = base64.b64encode(image_bytes).decode("ascii")
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{encoded}"},
                },
            ],
        },
    ]
    payload = _payload(
        settings,
        model=settings.vision_model,
        messages=messages,
        max_tokens=max_tokens,
        temperature=0.0,
    )
    data = await _post(settings, payload, timeout_s)
    content = _message_content(data)
    if not content.strip():
        finish = (data.get("choices") or [{}])[0].get("finish_reason")
        raise LLMError(f"The vision model returned no text (finish={finish}).")
    return content.strip()


__all__ = [
    "LLMError",
    "chat_json",
    "llm_available",
    "parse_json_object",
    "vision_text",
]
