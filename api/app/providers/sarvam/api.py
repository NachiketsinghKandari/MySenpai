"""Sarvam provider: shared errors and request shapes."""

from __future__ import annotations

from dataclasses import dataclass

from ..contracts import ProviderError


class SarvamError(ProviderError):
    pass


@dataclass(frozen=True)
class TTSFormat:
    """One explicit TTS policy: live playback or compiled speech.

    Both paths share this request builder; they differ only in the format,
    timeout and retry budget a caller asks for.
    """

    codec: str
    sample_rate: int
    timeout_s: float
    retries: int = 0
    backoff_s: float = 0.0
    media_type: str = "audio/mpeg"


LIVE_TTS = TTSFormat("mp3", 22_050, 30.0, 0, 0.0, "audio/mpeg")
# The daily compiler can outpace the per-minute quota on a large bank, so the
# build path backs off instead of leaving half a chapter uncompiled.
BUILD_TTS = TTSFormat("wav", 24_000, 60.0, 3, 1.5, "audio/wav")

MAX_TTS_CHARS = 2400
STT_URL = "wss://api.sarvam.ai/speech-to-text-realtime/ws"
TTS_URL = "https://api.sarvam.ai/text-to-speech"

__all__ = [
    "BUILD_TTS",
    "LIVE_TTS",
    "MAX_TTS_CHARS",
    "STT_URL",
    "TTS_URL",
    "SarvamError",
    "TTSFormat",
]
