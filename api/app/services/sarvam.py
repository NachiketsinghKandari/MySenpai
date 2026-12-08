"""Compatibility shim for `app.providers.sarvam`."""

from app.providers.sarvam.base import (
    BUILD_TTS,
    LIVE_TTS,
    MAX_TTS_CHARS,
    SarvamError,
    TTSFormat,
)
from app.providers.sarvam.stt import SarvamSTT
from app.providers.sarvam.tts import SarvamTTS

__all__ = [
    "BUILD_TTS",
    "LIVE_TTS",
    "MAX_TTS_CHARS",
    "SarvamError",
    "SarvamSTT",
    "SarvamTTS",
    "TTSFormat",
]
