from __future__ import annotations

from app.config import Settings


def test_deepgram_is_used_for_english_only():
    settings = Settings(
        voice_provider="sarvam",
        stt_provider="deepgram",
        sarvam_api_key="sarvam-test",
        deepgram_api_key="deepgram-test",
    )
    assert settings.resolve_voice_providers("en") == ("sarvam", "deepgram")
    assert settings.resolve_voice_providers("hi") == ("sarvam", "sarvam")
    assert settings.resolve_voice_providers("hinglish") == ("sarvam", "sarvam")


def test_missing_deepgram_key_falls_back_to_sarvam_for_english():
    settings = Settings(
        voice_provider="sarvam",
        stt_provider="deepgram",
        sarvam_api_key="sarvam-test",
        deepgram_api_key=None,
    )
    assert settings.resolve_voice_providers("en") == ("sarvam", "sarvam")
