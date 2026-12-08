"""Compatibility shim for `app.voice.catalog`."""

from app.voice.catalog import (
    DEFAULT_TTS_LANGUAGE,
    DEFAULT_TTS_VOICE,
    INDIC_LANGUAGES,
    TTS_LANGUAGES,
    TTS_VOICES,
    language_code_for,
    pace_for,
    voice_for,
)

__all__ = [
    "DEFAULT_TTS_LANGUAGE",
    "DEFAULT_TTS_VOICE",
    "INDIC_LANGUAGES",
    "TTS_LANGUAGES",
    "TTS_VOICES",
    "language_code_for",
    "pace_for",
    "voice_for",
]
