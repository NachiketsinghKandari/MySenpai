from __future__ import annotations

import base64
import json
from datetime import UTC, datetime

from pipecat.frames.frames import (
    EndFrame,
    InputAudioRawFrame,
    InterruptionFrame,
    TranscriptionFrame,
)
from pipecat.serializers.base_serializer import FrameSerializer

from .control_frames import (
    TutorEndFrame,
    TutorInputStateFrame,
    TutorPlaybackDoneFrame,
    TutorReadbackFrame,
    TutorReadyFrame,
    TutorRepeatFrame,
    TutorStillThereFrame,
)

# The browser already sends 16 kHz mono PCM. Keep the wire format explicit so
# Pipecat can resample if the pipeline changes later.
INPUT_SAMPLE_RATE = 16000
OUTPUT_SAMPLE_RATE = 24000
# One second of 16 kHz mono PCM16. The browser sends ~100 ms frames; anything
# this large is a bug or an abuse and must not reach the VAD.
MAX_INPUT_AUDIO_BYTES = INPUT_SAMPLE_RATE * 2
MAX_PLAYBACK_ID_CHARS = 128
PLAYBACK_REASONS = frozenset({"ended", "skipped"})
_INPUT_STATES = frozenset({"opening", "ready", "typing", "paused"})


class MySenpaiFrameSerializer(FrameSerializer):
    """Minimal JSON bridge for the existing MySenpai browser client.

    Incoming:
      {"type":"audio","data":"<base64 PCM16>"}
      {"type":"transcript","text":"...","final":true,"source":"typed"}
      {"type":"readback","text":"..."}
      {"type":"playback.done","question_id":"...","reveal_id":"...","reason":"ended"}
      {"type":"input","state":"opening|ready|typing|paused"}
      {"type":"repeat"}
      {"type":"interrupt"}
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

    @staticmethod
    def _audio_frame(payload: dict):
        encoded = payload.get("data") or ""
        try:
            audio = base64.b64decode(encoded)
        except Exception:
            return None
        # PCM16 frames are two bytes per sample. An odd or multi-second
        # payload would break the VAD's int16 view or block the loop.
        if not audio or len(audio) % 2 or len(audio) > MAX_INPUT_AUDIO_BYTES:
            return None
        return InputAudioRawFrame(audio=audio, sample_rate=INPUT_SAMPLE_RATE, num_channels=1)

    @staticmethod
    def _playback_done_frame(payload: dict):
        question_id = str(payload.get("question_id") or "")
        reveal_id = str(payload.get("reveal_id") or "")
        reason = str(payload.get("reason") or "")
        if (
            not question_id
            or len(question_id) > MAX_PLAYBACK_ID_CHARS
            or not reveal_id
            or len(reveal_id) > MAX_PLAYBACK_ID_CHARS
            or reason not in PLAYBACK_REASONS
        ):
            return None
        return TutorPlaybackDoneFrame(question_id=question_id, reveal_id=reveal_id, reason=reason)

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
        if kind == "input":
            state = str(payload.get("state") or "").strip().lower()
            if state not in _INPUT_STATES:
                return None
            return TutorInputStateFrame(state=state)
        if kind == "audio":
            return self._audio_frame(payload)

        if kind == "transcript":
            text = str(payload.get("text") or "").strip()
            if not text:
                return None
            source = str(payload.get("source") or "typed")
            return TranscriptionFrame(
                text=text,
                user_id=source,
                timestamp=datetime.now(UTC).isoformat(),
            )

        if kind == "readback":
            text = str(payload.get("text") or "").strip()
            return TutorReadbackFrame(text=text)

        if kind == "playback.done":
            return self._playback_done_frame(payload)

        if kind == "repeat":
            return TutorRepeatFrame()

        if kind == "still_there":
            return TutorStillThereFrame()

        if kind == "interrupt":
            return InterruptionFrame()

        if kind == "end":
            return TutorEndFrame()

        return None


__all__ = ["EndFrame", "MySenpaiFrameSerializer"]
