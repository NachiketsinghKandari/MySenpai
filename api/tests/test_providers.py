from __future__ import annotations

import pytest

from app.settings import Settings, VoiceConfigError


def _settings(**overrides) -> Settings:
    """A fully specified Settings so the local .env cannot leak into a test."""
    base: dict = {
        "sarvam_api_key": "sarvam-test",
        "deepgram_api_key": "deepgram-test",
        "voice_provider": "auto",
        "tts_provider": None,
        "tts_provider_en": None,
        "tts_provider_hi": None,
        "tts_provider_hinglish": None,
        "tts_provider_mr": None,
        "stt_provider": "auto",
        "stt_provider_en": None,
        "stt_provider_hi": None,
        "stt_provider_hinglish": None,
        "stt_provider_mr": None,
    }
    base.update(overrides)
    return Settings(**base)


def test_auto_routes_english_to_deepgram_and_indic_to_sarvam():
    settings = _settings()
    assert settings.resolve_voice_providers("en") == ("sarvam", "deepgram")
    assert settings.resolve_voice_providers("hi") == ("sarvam", "sarvam")
    assert settings.resolve_voice_providers("hinglish") == ("sarvam", "sarvam")
    assert settings.resolve_voice_providers("mr") == ("sarvam", "sarvam")


def test_forced_sarvam_wins_for_every_language():
    settings = _settings(stt_provider="sarvam")
    for language in ("en", "hi", "hinglish", "mr"):
        assert settings.resolve_stt_provider(language) == "sarvam"


def test_forced_deepgram_wins_for_every_language():
    settings = _settings(stt_provider="deepgram")
    for language in ("en", "hi", "hinglish", "mr"):
        assert settings.resolve_stt_provider(language) == "deepgram"


def test_per_language_override_beats_the_global_choice():
    settings = _settings(stt_provider="deepgram", stt_provider_hi="sarvam")
    assert settings.resolve_stt_provider("en") == "deepgram"
    assert settings.resolve_stt_provider("hi") == "sarvam"


def test_forced_deepgram_without_key_fails_loudly():
    settings = _settings(stt_provider="deepgram", deepgram_api_key=None)
    with pytest.raises(VoiceConfigError, match="DEEPGRAM_API_KEY"):
        settings.resolve_stt_provider("en")


def test_forced_sarvam_without_key_fails_loudly():
    settings = _settings(stt_provider="sarvam", sarvam_api_key=None)
    with pytest.raises(VoiceConfigError, match="SARVAM_API_KEY"):
        settings.resolve_stt_provider("hi")


def test_deepgram_is_not_a_tts_provider():
    settings = _settings(tts_provider="deepgram", deepgram_api_key="key")
    with pytest.raises(VoiceConfigError, match="Unknown TTS_PROVIDER"):
        settings.resolve_tts_provider("en")


def test_unknown_stt_provider_is_rejected():
    settings = _settings(stt_provider="whisper")
    with pytest.raises(VoiceConfigError, match="Unknown STT_PROVIDER"):
        settings.resolve_stt_provider("en")


def test_auto_falls_back_to_browser_only_when_no_keys_exist():
    settings = _settings(sarvam_api_key=None, deepgram_api_key=None)
    for language in ("en", "hi", "hinglish", "mr"):
        assert settings.resolve_stt_provider(language) == "browser"
    assert settings.resolve_tts_provider() == "browser"


def test_tts_provider_overrides_the_legacy_alias():
    settings = _settings(voice_provider="sarvam", tts_provider="browser")
    assert settings.resolve_tts_provider() == "browser"


def test_legacy_voice_provider_still_works():
    settings = _settings(voice_provider="sarvam", tts_provider=None)
    assert settings.resolve_tts_provider() == "sarvam"


def test_voice_config_errors_collects_the_broken_variable():
    settings = _settings(stt_provider="deepgram", deepgram_api_key=None)
    errors = settings.voice_config_errors()
    assert len(errors) == 1
    assert "DEEPGRAM_API_KEY" in errors[0]


def test_voice_config_errors_is_empty_for_a_valid_auto_setup():
    assert _settings().voice_config_errors() == []


def test_voice_routing_reports_every_language():
    routing = _settings().voice_routing()
    assert routing["tts"] == "sarvam"
    assert routing["stt"] == {
        "en": "deepgram",
        "hi": "sarvam",
        "hinglish": "sarvam",
        "mr": "sarvam",
    }
    assert routing["choice"] == {"tts": "auto", "stt": "auto"}
    assert routing["vad"] == "silero"


def test_tts_routing_matrix_per_language():
    settings = _settings(
        tts_provider_en="browser",
        tts_provider_hi="sarvam",
        tts_provider_hinglish="browser",
        tts_provider_mr="sarvam",
    )
    assert settings.resolve_tts_provider("en") == "browser"
    assert settings.resolve_tts_provider("hi") == "sarvam"
    assert settings.resolve_tts_provider("hinglish") == "browser"
    assert settings.resolve_tts_provider("mr") == "sarvam"
    # An unsupported session language resolves as English, like STT does.
    assert settings.resolve_tts_provider("kn") == "browser"


def test_tts_language_override_beats_global():
    settings = _settings(tts_provider="browser", tts_provider_mr="sarvam")
    assert settings.resolve_tts_provider("en") == "browser"
    assert settings.resolve_tts_provider("mr") == "sarvam"


def test_tts_global_forced_provider_beats_auto():
    settings = _settings(tts_provider="browser")
    for language in ("en", "hi", "hinglish", "mr"):
        assert settings.resolve_tts_provider(language) == "browser"


def test_tts_auto_without_key_is_browser():
    settings = _settings(sarvam_api_key=None)
    for language in ("en", "hi", "hinglish", "mr"):
        assert settings.resolve_tts_provider(language) == "browser"


def test_tts_override_with_missing_key_raises():
    settings = _settings(sarvam_api_key=None, tts_provider_mr="sarvam")
    assert settings.resolve_tts_provider("en") == "browser"
    with pytest.raises(VoiceConfigError, match="TTS_PROVIDER_MR"):
        settings.resolve_tts_provider("mr")


def test_voice_config_errors_collects_a_broken_tts_override():
    settings = _settings(tts_provider_mr="google")
    errors = settings.voice_config_errors()
    assert len(errors) == 1
    assert "TTS_PROVIDER_MR" in errors[0]


def test_voice_routing_reports_tts_per_language():
    routing = _settings(tts_provider_mr="browser").voice_routing()
    assert routing["tts"] == "sarvam"
    assert routing["tts_by_language"] == {
        "en": "sarvam",
        "hi": "sarvam",
        "hinglish": "sarvam",
        "mr": "browser",
    }


def test_readback_policy_unchanged():
    """Readback keeps English on Deepgram and Indic on Sarvam."""
    from app.routers.voice_readback import readback_provider

    settings = _settings(tts_provider="browser", tts_provider_mr="sarvam")
    assert readback_provider("en", settings) == "deepgram"
    assert readback_provider("hinglish", settings) == "sarvam"
    assert readback_provider("hi", settings) == "sarvam"
    assert readback_provider("mr", settings) == "sarvam"

    no_key = _settings(sarvam_api_key=None, tts_provider_hi="browser")
    assert readback_provider("hi", no_key) == "deepgram"
