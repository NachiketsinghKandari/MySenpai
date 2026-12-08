"""Compatibility shim for `app.providers.deepgram.tts`."""

from app.providers.deepgram.tts import (
    MAX_TTS_CHARS,
    VOICE_BY_LANGUAGE,
    DeepgramTTS,
    DeepgramTTSError,
)

__all__ = [
    "MAX_TTS_CHARS",
    "VOICE_BY_LANGUAGE",
    "DeepgramTTS",
    "DeepgramTTSError",
]
