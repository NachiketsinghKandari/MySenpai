from __future__ import annotations

import base64
import json
from datetime import datetime, timezone

from pipecat.frames.frames import (
    EndFrame,
    InputAudioRawFrame,
    InterruptionFrame,
    TranscriptionFrame,
)
from pipecat.serializers.base_serializer import FrameSerializer

from .pipecat_frames import (
    TutorEndFrame,
    TutorHintFrame,
    TutorReadbackFrame,
    TutorReadyFrame,
    TutorRepeatFrame,
    TutorSilenceFrame,
)

# The browser already sends 16 kHz mono PCM. Keep the wire format explicit so
# Pipecat can resample if the pipeline changes later.
INPUT_SAMPLE_RATE = 16000
OUTPUT_SAMPLE_RATE = 24000
# One second of 16 kHz mono PCM16. The browser sends ~100 ms frames; anything
# this large is a bug or an abuse and must not reach the VAD.
MAX_INPUT_AUDIO_BYTES = INPUT_SAMPLE_RATE * 2


class MySenpaiFrameSerializer(FrameSerializer):
    """Minimal JSON bridge for the existing MySenpai browser client.

    Incoming:
      {"type":"audio","data":"<base64 PCM16>"}
      {"type":"transcript","text":"...","final":true,"source":"typed"}
      {"type":"readback","text":"..."}
      {"type":"repeat"}
      {"type":"interrupt"}
      {"type":"silence"}
      {"type":"hint"}
      {"type":"end"}

    Outgoing audio is sent directly by the WebSocket TTS sink, not through
    Pipecat's output transport, so serialize() is intentionally empty.
    """

    def __init__(self) -> None:
        super().__init__(
            FrameSerializer.InputParams(
                audio_in_sample_rate=INPUT_SAMPLE_RATE,
                audio_out_sample_rate=OUTPUT_SAMPLE_RATE,
            )
        )

    async def serialize(self, frame) -> str | bytes | None:
        return None

    async def deserialize(self, data: str | bytes):
        if isinstance(data, bytes):
            return InputAudioRawFrame(
                audio=data,
                sample_rate=INPUT_SAMPLE_RATE,
                num_channels=1,
            )

        try:
            payload = json.loads(data)
        except (TypeError, json.JSONDecodeError):
            return None

        kind = payload.get("type")
        if kind == "ready":
            return TutorReadyFrame()
        if kind == "audio":
            encoded = payload.get("data") or ""
            try:
                audio = base64.b64decode(encoded)
            except Exception:
                return None
            if not audio or len(audio) % 2:
                # PCM16 frames are two bytes per sample. An odd tail makes
                # numpy's int16 view raise inside the VAD and kills the
                # session; a multi-second payload would block the loop.
                return None
            if len(audio) > MAX_INPUT_AUDIO_BYTES:
                return None
            return InputAudioRawFrame(
                audio=audio,
                sample_rate=INPUT_SAMPLE_RATE,
                num_channels=1,
            )

        if kind == "transcript":
            text = str(payload.get("text") or "").strip()
            if not text:
                return None
            source = str(payload.get("source") or "typed")
            return TranscriptionFrame(
                text=text,
                user_id=source,
                timestamp=datetime.now(timezone.utc).isoformat(),
            )

        if kind == "readback":
            text = str(payload.get("text") or "").strip()
            return TutorReadbackFrame(text=text)

        if kind == "repeat":
            return TutorRepeatFrame()

        if kind == "interrupt":
            return InterruptionFrame()

        if kind == "silence":
            return TutorSilenceFrame()

        if kind == "hint":
            return TutorHintFrame()

        if kind == "end":
            return TutorEndFrame()

        return None


__all__ = ["MySenpaiFrameSerializer", "EndFrame"]
