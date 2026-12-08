from __future__ import annotations

import asyncio
import base64
import json

from pipecat.frames.frames import InputAudioRawFrame, InterruptionFrame, TranscriptionFrame

from app.tutor.session.control_frames import (
    TutorEndFrame,
    TutorHintFrame,
    TutorReadbackFrame,
    TutorReadyFrame,
    TutorRepeatFrame,
    TutorSilenceFrame,
)
from app.tutor.session.wire_serializer import MySenpaiFrameSerializer


def deserialize(payload: dict):
    return asyncio.run(MySenpaiFrameSerializer().deserialize(json.dumps(payload)))


def test_audio_frame_decode():
    frame = deserialize({"type": "audio", "data": base64.b64encode(b"\x01\x02" * 1600).decode()})
    assert isinstance(frame, InputAudioRawFrame)
    assert frame.sample_rate == 16000
    assert frame.num_channels == 1
    assert len(frame.audio) == 3200


def test_odd_length_audio_is_rejected():
    # A stray byte is not a PCM16 sample; the VAD's int16 view would raise.
    payload = base64.b64encode(b"\x01\x02\x03").decode()
    assert deserialize({"type": "audio", "data": payload}) is None


def test_oversized_audio_chunk_is_rejected():
    payload = base64.b64encode(b"\x00\x00" * 16001).decode()
    assert deserialize({"type": "audio", "data": payload}) is None


def test_typed_transcript():
    frame = deserialize({"type": "transcript", "text": "Plants make food.", "final": True})
    assert isinstance(frame, TranscriptionFrame)
    assert frame.text == "Plants make food."
    assert frame.user_id == "typed"


def test_control_frames():
    assert isinstance(deserialize({"type": "interrupt"}), InterruptionFrame)
    assert isinstance(deserialize({"type": "silence"}), TutorSilenceFrame)
    assert isinstance(deserialize({"type": "hint"}), TutorHintFrame)
    assert isinstance(deserialize({"type": "end"}), TutorEndFrame)
    assert isinstance(deserialize({"type": "repeat"}), TutorRepeatFrame)
    assert isinstance(deserialize({"type": "ready"}), TutorReadyFrame)


def test_readback_frame_carries_the_transcript():
    frame = deserialize({"type": "readback", "text": "Plants make food."})
    assert isinstance(frame, TutorReadbackFrame)
    assert frame.text == "Plants make food."


def test_unknown_message_is_ignored():
    assert deserialize({"type": "unknown"}) is None
