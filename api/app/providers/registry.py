"""Provider registry: one lookup, no provider branches in the router."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..settings import VoiceConfigError
from .contracts import SttRequest, TtsRequest
from .deepgram.streaming_stt import build_live as build_deepgram_stt
from .sarvam.streaming_tts import build_live as build_sarvam_tts
from .sarvam.streaming_stt import build_live as build_sarvam_stt

LIVE_STT: dict[str, Callable[[SttRequest], Any]] = {
    "sarvam": build_sarvam_stt,
    "deepgram": build_deepgram_stt,
}

LIVE_TTS: dict[str, Callable[[TtsRequest], Any]] = {
    "sarvam": build_sarvam_tts,
}


def build_live_stt(provider: str, request: SttRequest) -> Any:
    builder = LIVE_STT.get(provider)
    if builder is None:
        raise VoiceConfigError(
            f"No live STT builder for {provider!r}. "
            f"Available: {', '.join(sorted(LIVE_STT))}."
        )
    return builder(request)


def build_live_tts(provider: str, request: TtsRequest) -> Any:
    builder = LIVE_TTS.get(provider)
    if builder is None:
        raise VoiceConfigError(
            f"No live TTS builder for {provider!r}. "
            f"Available: {', '.join(sorted(LIVE_TTS))}."
        )
    return builder(request)


__all__ = ["LIVE_STT", "LIVE_TTS", "build_live_stt", "build_live_tts"]
