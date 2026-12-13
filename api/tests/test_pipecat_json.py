from __future__ import annotations

import asyncio
import base64
import json

from pipecat.frames.frames import InputAudioRawFrame, InterruptionFrame, TranscriptionFrame

from app.tutor.session.control_frames import (
    TutorEndFrame,
    TutorInputStateFrame,
    TutorPlaybackDoneFrame,
    TutorReadbackFrame,
    TutorReadyFrame,
    TutorRepeatFrame,
    TutorStillThereFrame,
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
    # The silence control is gone end-to-end; an old client sending it is
    # simply an unknown kind and must map to None, never coach directly.
    assert deserialize({"type": "silence"}) is None
    # The hint control is gone end-to-end; an old client sending it is
    # simply an unknown kind and must map to None.
    assert deserialize({"type": "hint"}) is None
    assert isinstance(deserialize({"type": "end"}), TutorEndFrame)
    assert isinstance(deserialize({"type": "repeat"}), TutorRepeatFrame)
    assert isinstance(deserialize({"type": "still_there"}), TutorStillThereFrame)
    assert isinstance(deserialize({"type": "ready"}), TutorReadyFrame)
    input_frame = deserialize({"type": "input", "state": "typing"})
    assert isinstance(input_frame, TutorInputStateFrame)
    assert input_frame.state == "typing"
    assert deserialize({"type": "input", "state": "opening"}).state == "opening"
    assert deserialize({"type": "input", "state": "paused"}).state == "paused"
    assert deserialize({"type": "input", "state": "not-a-state"}) is None


def test_still_there_copy_exists_for_every_language():
    from app.tutor.language.registry import LANGUAGES, copy_for

    for code in LANGUAGES:
        assert copy_for(code)["still_there"].strip(), code


def test_readback_frame_carries_the_transcript():
    frame = deserialize({"type": "readback", "text": "Plants make food."})
    assert isinstance(frame, TutorReadbackFrame)
    assert frame.text == "Plants make food."


def test_unknown_message_is_ignored():
    assert deserialize({"type": "unknown"}) is None


def test_playback_done_frame_carries_the_correlation():
    frame = deserialize(
        {
            "type": "playback.done",
            "question_id": "q-photosynthesis",
            "reveal_id": "rev-abc123",
            "reason": "ended",
        }
    )
    assert isinstance(frame, TutorPlaybackDoneFrame)
    assert frame.question_id == "q-photosynthesis"
    assert frame.reveal_id == "rev-abc123"
    assert frame.reason == "ended"


def test_playback_done_skipped_reason_is_accepted():
    frame = deserialize(
        {
            "type": "playback.done",
            "question_id": "q1",
            "reveal_id": "rev-abc123",
            "reason": "skipped",
        }
    )
    assert isinstance(frame, TutorPlaybackDoneFrame)
    assert frame.reason == "skipped"


def test_malformed_playback_done_is_rejected():
    assert deserialize(
        {"type": "playback.done", "question_id": "q1", "reveal_id": "r1", "reason": "done"}
    ) is None
    assert deserialize(
        {"type": "playback.done", "question_id": "q1", "reason": "ended"}
    ) is None
    assert deserialize(
        {"type": "playback.done", "question_id": "", "reveal_id": "r1", "reason": "ended"}
    ) is None
    assert deserialize(
        {
            "type": "playback.done",
            "question_id": "q" * 129,
            "reveal_id": "r1",
            "reason": "ended",
        }
    ) is None
    assert deserialize(
        {
            "type": "playback.done",
            "question_id": "q1",
            "reveal_id": "r" * 129,
            "reason": "ended",
        }
    ) is None
