"""Configuration contracts that the old suite only covered with both keys
present or both absent.

The deployment table in the README promises `auto` per provider; these tests
pin the partial-key cases and the forced-TTS failure.
"""

from __future__ import annotations

import pytest

from app.settings import Settings, VoiceConfigError


def test_the_test_environment_does_not_read_the_developer_dotenv():
    """A test run must not use production keys, VAD or LLM settings."""
    from app.settings import get_settings

    settings = get_settings()
    assert settings.app_env == "test"
    assert settings.llm_ready is False
    assert not settings.sarvam_api_key
    assert not settings.deepgram_api_key


def _settings(**overrides) -> Settings:
    base: dict = {
        "_env_file": None,
        "voice_provider": "auto",
        "tts_provider": None,
        "stt_provider": "auto",
        "stt_provider_en": None,
        "stt_provider_hi": None,
        "stt_provider_hinglish": None,
        "stt_provider_mr": None,
        "sarvam_api_key": None,
        "deepgram_api_key": None,
    }
    base.update(overrides)
    return Settings(**base)


def test_auto_with_only_deepgram_still_listens_to_indic():
    settings = _settings(deepgram_api_key="deepgram-test")
    for language in ("en", "hi", "hinglish", "mr"):
        assert settings.resolve_stt_provider(language) == "deepgram"
    # No Sarvam key means no Sarvam voice.
    assert settings.resolve_tts_provider() == "browser"


def test_auto_with_only_sarvam_still_listens_to_english():
    settings = _settings(sarvam_api_key="sarvam-test")
    for language in ("en", "hi", "hinglish", "mr"):
        assert settings.resolve_stt_provider(language) == "sarvam"
    assert settings.resolve_tts_provider() == "sarvam"


def test_forced_tts_without_a_key_fails_loudly():
    settings = _settings(tts_provider="sarvam")
    with pytest.raises(VoiceConfigError, match="SARVAM_API_KEY"):
        settings.resolve_tts_provider()


def test_a_bad_per_language_override_names_its_variable():
    settings = _settings(stt_provider_hi="whisper")
    with pytest.raises(VoiceConfigError, match="STT_PROVIDER_HI"):
        settings.resolve_stt_provider("hi")
