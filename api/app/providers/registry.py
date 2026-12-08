"""Provider registry: name in, adapter out, no vendor branches in transport."""

from __future__ import annotations

from typing import TypeVar

from pipecat.processors.frame_processor import FrameProcessor

from ..settings import Settings, VoiceConfigError
from .contracts import (
    LiveSttBuilder,
    LiveTtsBuilder,
    ReadbackTtsBuilder,
    ReadbackVoice,
    SttRequest,
    TtsRequest,
)
from .deepgram.readback_tts import DeepgramTTS
from .deepgram.streaming_stt import build_live as build_deepgram_stt
from .sarvam.rest_tts import SarvamTTS
from .sarvam.streaming_stt import build_live as build_sarvam_stt
from .sarvam.streaming_tts import build_live as build_sarvam_tts

LIVE_STT: dict[str, LiveSttBuilder] = {
    "sarvam": build_sarvam_stt,
    "deepgram": build_deepgram_stt,
}

LIVE_TTS: dict[str, LiveTtsBuilder] = {
    "sarvam": build_sarvam_tts,
}

READBACK_TTS: dict[str, ReadbackTtsBuilder] = {
    "sarvam": SarvamTTS,
    "deepgram": DeepgramTTS,
}


Builder = TypeVar("Builder")


def _builder(role: str, builders: dict[str, Builder], provider: str) -> Builder:
    builder = builders.get(provider)
    if builder is None:
        raise VoiceConfigError(
            f"No {role} builder for {provider!r}. "
            f"Available: {', '.join(sorted(builders))}."
        )
    return builder


def build_live_stt(provider: str, request: SttRequest) -> FrameProcessor:
    return _builder("STT", LIVE_STT, provider)(request)


def build_live_tts(provider: str, request: TtsRequest) -> FrameProcessor:
    return _builder("TTS", LIVE_TTS, provider)(request)


def build_readback_tts(provider: str, settings: Settings) -> ReadbackVoice:
    return _builder("read-back TTS", READBACK_TTS, provider)(settings)


__all__ = [
    "LIVE_STT",
    "LIVE_TTS",
    "READBACK_TTS",
    "build_live_stt",
    "build_live_tts",
    "build_readback_tts",
]
