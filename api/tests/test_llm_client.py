from __future__ import annotations

from app.settings import Settings
from app.platform.llm_client import _payload


def _payload_for(settings: Settings) -> dict:
    return _payload(
        settings,
        model=settings.llm_model,
        messages=[{"role": "user", "content": "hi"}],
        max_tokens=180,
        temperature=0.3,
    )


def test_reasoning_effort_is_settable_from_env(monkeypatch):
    """The coach's effort must be an env switch, not a code edit."""
    monkeypatch.setenv("LLM_REASONING_EFFORT", "low")
    payload = _payload_for(Settings())
    assert payload["reasoning_effort"] == "low"
    # The latency budget stays small whatever the effort is.
    assert payload["max_tokens"] == 180


def test_blank_reasoning_effort_leaves_the_provider_default(monkeypatch):
    monkeypatch.setenv("LLM_REASONING_EFFORT", "")
    payload = _payload_for(Settings())
    assert "reasoning_effort" not in payload


def test_models_are_settable_from_env(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "vendor/small-model")
    monkeypatch.setenv("LLM_VISION_MODEL", "vendor/vision-model")
    settings = Settings()
    assert settings.llm_model == "vendor/small-model"
    assert settings.vision_model == "vendor/vision-model"


def test_vision_falls_back_to_the_text_model(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "vendor/small-model")
    monkeypatch.setenv("LLM_VISION_MODEL", "")
    settings = Settings()
    assert settings.vision_model == "vendor/small-model"
