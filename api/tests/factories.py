"""Shared test factories.

Every Settings built in a test must opt out of the developer's ``api/.env``.
Keeping the base here also stops the provider tests from drifting apart.
"""

from __future__ import annotations

from typing import Any

from app.settings import Settings


def settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "_env_file": None,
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
        "sarvam_tts_model": "bulbul:v4-flash",
        "sarvam_tts_speaker": "fallback_speaker",
        "sarvam_tts_language": "xx-IN",
        "sarvam_tts_pace": 1.2,
        "sarvam_tts_pace_indic": 1.0,
        "deepgram_tts_speed": 1.2,
        "deepgram_tts_speed_indic": 1.0,
    }
    base.update(overrides)
    return Settings(**base)
