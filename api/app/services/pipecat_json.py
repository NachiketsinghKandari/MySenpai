"""Compatibility shim for `app.tutor.session.serializer`."""

from pipecat.frames.frames import EndFrame

from app.tutor.session.serializer import (
    INPUT_SAMPLE_RATE,
    MAX_INPUT_AUDIO_BYTES,
    OUTPUT_SAMPLE_RATE,
    MySenpaiFrameSerializer,
)

__all__ = [
    "INPUT_SAMPLE_RATE",
    "MAX_INPUT_AUDIO_BYTES",
    "OUTPUT_SAMPLE_RATE",
    "EndFrame",
    "MySenpaiFrameSerializer",
]
