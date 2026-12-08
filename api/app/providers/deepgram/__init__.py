"""Deepgram: Nova-3 streaming STT, Flux TTS and Listen alignment."""

from .alignment import ALIGNMENT_VERSION, ENVELOPE_VERSION, Alignment, align_wav
from .stt import NonFinalizingDeepgramSTT, build_keyterms
from .tts import VOICE_BY_LANGUAGE, DeepgramTTS, DeepgramTTSError

__all__ = [
    "ALIGNMENT_VERSION",
    "ENVELOPE_VERSION",
    "Alignment",
    "DeepgramTTS",
    "DeepgramTTSError",
    "NonFinalizingDeepgramSTT",
    "VOICE_BY_LANGUAGE",
    "align_wav",
    "build_keyterms",
]
